"""MCPClient：单个 MCP server 的连接封装

支持 stdio（子进程）与 sse（HTTP）两种传输。
生产场景通过 session_factory 注入便于测试。

协议：
- ``session_factory`` 是一个 sync callable，调用后返回一个 async context manager；
- 该 async context manager 的 ``__aenter__`` 返回一个已就绪的 session 对象；
- MCPClient.connect 负责调 ``session.initialize()`` 与 ``session.list_tools()``。
"""
from __future__ import annotations

import asyncio
import json
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Any, Callable, NamedTuple, Optional

from config.log_config import get_logger
from core.exceptions import (
    MCPServerUnavailableError,
    MCPTimeoutError,
    MCPToolError,
)
from mcp_core.circuit_breaker import CircuitBreaker
from mcp_core.server_config import ServerConfig

logger = get_logger("mcp.client")


class ToolInfo(NamedTuple):
    """工具元信息"""

    name: str
    description: str


class MCPClient:
    """单个 MCP server 的连接封装

    用法：
        client = MCPClient(config)
        await client.connect()
        tools = await client.list_tools()
        result = await client.call_tool("get_order", {"order_id": "ORD001"})
        await client.disconnect()
    """

    def __init__(
        self,
        config: ServerConfig,
        *,
        session_factory: Optional[Callable] = None,
    ):
        self.config = config
        self._session_factory = session_factory
        self._session: Any = None
        self._stack: Optional[AsyncExitStack] = None
        self._tools: list[ToolInfo] = []
        self._healthy: bool = False
        self.in_flight: int = 0  # Phase B 灰度重载用
        self._breaker = CircuitBreaker(
            fail_threshold=config.circuit_breaker.fail_threshold,
            cooldown_seconds=config.circuit_breaker.cooldown_seconds,
        )
        self._health_task: Optional[asyncio.Task] = None
        self._running: bool = False
        self._needs_reconnect: bool = False  # health_loop 标记，call_tool 时延迟重连

    @property
    def healthy(self) -> bool:
        return self._healthy

    def _default_session_factory(self):
        """默认实现：走 stdio_client / sse_client + ClientSession

        返回一个 async context manager，yield 已就绪的 ClientSession。
        SDK 的 import 放在函数内部，避免本地 mcp 包屏蔽时的副作用扩散。
        """

        @asynccontextmanager
        async def _ctx():
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client
            from mcp.client.sse import sse_client

            if self.config.transport == "stdio":
                params = StdioServerParameters(
                    command=self.config.command,
                    args=list(self.config.args),
                )
                transport_ctx = stdio_client(params)
            else:
                transport_ctx = sse_client(self.config.url)

            async with transport_ctx as (read, write):
                async with ClientSession(read, write) as session:
                    yield session

        return _ctx()

    async def _establish(self) -> None:
        """建立连接并发现工具（不含 health_task 管理）

        connect 与 _reconnect 共用此方法。失败时清理资源并抛异常。
        """
        factory = self._session_factory or self._default_session_factory
        try:
            ctx = factory()
            self._stack = AsyncExitStack()
            self._session = await self._stack.enter_async_context(ctx)
            await self._session.initialize()
            tools_result = await self._session.list_tools()
            self._tools = [
                ToolInfo(name=t.name, description=getattr(t, "description", "") or "")
                for t in tools_result.tools
            ]
        except Exception as e:
            logger.error(f"MCP server {self.config.name} 连接失败: {e}")
            self._healthy = False
            if self._stack is not None:
                try:
                    await self._stack.aclose()
                except Exception:
                    pass
                self._stack = None
            self._session = None
            raise MCPServerUnavailableError(self.config.name) from e

        self._healthy = True
        logger.info(
            f"MCP server {self.config.name} 已连接，工具: {[t.name for t in self._tools]}"
        )

    async def connect(self) -> None:
        """建立连接并发现工具，启动健康检查"""
        await self._establish()
        self._running = True
        if self.config.health_check_interval > 0 and self._health_task is None:
            self._health_task = asyncio.create_task(self._health_loop())

    async def list_tools(self) -> list[ToolInfo]:
        return list(self._tools)

    async def call_tool(self, name: str, params: dict) -> Any:
        # 延迟重连：health_loop 标记的，在主任务上下文执行（避免跨任务 cancel scope）
        if self._needs_reconnect:
            self._needs_reconnect = False
            logger.info(f"MCP server {self.config.name} 检测到待重连标记，执行延迟重连")
            await self._reconnect()
        if not self._breaker.can_call():
            raise MCPServerUnavailableError(
                f"{self.config.name} 熔断器开启中（state={self._breaker.state}）"
            )
        if not self._healthy:
            raise MCPServerUnavailableError(self.config.name)

        self.in_flight += 1
        try:
            result = await asyncio.wait_for(
                self._session.call_tool(name, params),
                timeout=self.config.tool_timeout,
            )
            self._breaker.on_success()
            return self._normalize_result(result)
        except asyncio.TimeoutError as e:
            self._breaker.on_failure()
            logger.error(
                f"MCP server {self.config.name} 工具 {name} 超时 ({self.config.tool_timeout}s)"
            )
            raise MCPTimeoutError(
                f"工具 {self.config.name}.{name} 超时 ({self.config.tool_timeout}s)",
                tool_name=f"{self.config.name}.{name}",
                timeout=self.config.tool_timeout,
            ) from e
        except Exception as e:
            self._breaker.on_failure()
            logger.error(
                f"MCP server {self.config.name} 工具 {name} 执行失败: {e}"
            )
            raise MCPToolError(
                f"工具 {self.config.name}.{name} 执行失败: {e}",
                tool_name=f"{self.config.name}.{name}",
            ) from e
        finally:
            self.in_flight -= 1

    async def health_check(self) -> bool:
        if not self._session:
            return False
        try:
            await self._session.ping()
            self._healthy = True
            return True
        except Exception:
            self._healthy = False
            logger.warning(f"MCP server {self.config.name} 健康检查失败")
            return False

    def _normalize_result(self, result: Any) -> Any:
        """归一化 MCP 返回值为纯 dict/str，便于上层 agent 使用

        - FakeSession（测试）返回纯 dict/str：直接返回，不影响测试
        - 真实 SDK 返回 CallToolResult：优先取 structuredContent，
          否则取 content[0].text 并尝试 json.loads，最终回退为 str
        - **错误响应（result.isError=True）**：主动抛 MCPToolError，
          让上层 except ToolError 能正确捕获（否则错误信息会被当成
          "成功返回的字符串" 传给 agent，agent 继续 .get() 字典方法就崩）

        设计权衡：
        - 在 normalize 阶段而不是 call_tool 阶段处理：MCP 协议的 isError
          是 CallToolResult 对象的属性，normalize 才能拿到
        - 抛出 MCPToolError 而非 ToolError：MCPToolError 是 MCP 层的统一
          错误类型，ToolError 是业务工具基类；agent 的 except ToolError
          能 catch MCPToolError 因为后者继承自 MCPError → EcomAgentError
        """
        # 非 SDK 对象（dict/str/list 等基础类型）：直接返回
        if not hasattr(result, "content"):
            return result
        try:
            from mcp.types import CallToolResult

            if not isinstance(result, CallToolResult):
                return result
        except ImportError:
            return result

        # ★ 关键：MCP 错误响应检测 —— 必须在取 content 之前
        # FastMCP 工具抛异常时，CallToolResult.isError=True，错误信息在 content[0].text
        if getattr(result, "isError", False):
            error_text = ""
            content = getattr(result, "content", None) or []
            if content:
                error_text = getattr(content[0], "text", "") or ""
            # 抛 MCPToolError，让上层 except ToolError/MCPToolError 捕获
            raise MCPToolError(
                f"MCP 工具错误: {error_text or '(无详细信息)'}",
                tool_name="(unknown)",  # 错误发生在 normalize 阶段，工具名可从 call_tool 传入（此处无 context）
            )

        # 优先用 structuredContent（FastMCP 工具返回 dict 时通常有此字段）
        if getattr(result, "structuredContent", None):
            return result.structuredContent
        # 否则从 content[0].text 提取
        content = getattr(result, "content", None) or []
        if content:
            text = getattr(content[0], "text", None)
            if text is not None:
                try:
                    return json.loads(text)
                except (json.JSONDecodeError, ValueError):
                    return text
        return None

    async def _health_loop(self) -> None:
        """后台健康检查循环

        只检测 + 标记，不直接调 _reconnect。
        因为 _reconnect 里的 _stack.aclose() 会触发 anyio 跨任务 cancel scope，
        导致主任务收到 CancelledError（BaseException，不被 except Exception 捕获）。
        改为标记 _needs_reconnect，由 call_tool 在主任务上下文延迟执行重连。
        """
        while self._running:
            await asyncio.sleep(self.config.health_check_interval)
            if not self._running:
                break
            await self._check_once()

    async def _check_once(self) -> None:
        """单次健康检查

        stdio 传输下 session.ping() 不稳定（MCP SDK 已知问题），
        ping 失败时用 list_tools 二次确认，仅当两者均失败才标记待重连。
        这样既保留故障自愈能力，又避免 ping 误报导致频繁重连。
        """
        # 第一轮：ping（加 5s 超时避免长时间挂起）
        try:
            await asyncio.wait_for(self._session.ping(), timeout=5.0)
            self._healthy = True
            return
        except Exception:
            pass  # ping 失败，进入二次确认

        # 第二轮：list_tools 二次确认（MCP 协议标准方法，FastMCP 必实现）
        try:
            await asyncio.wait_for(self._session.list_tools(), timeout=5.0)
            self._healthy = True
            logger.info(
                f"MCP server {self.config.name} ping 失败但 list_tools 成功，连接正常"
            )
            return
        except Exception:
            self._healthy = False
            self._needs_reconnect = True
            logger.warning(
                f"MCP server {self.config.name} 健康检查失败（ping+list_tools 均失败），已标记待重连"
            )

    async def _reconnect(self, max_retries: int = 3) -> None:
        """指数退避重连

        注意：此方法可能被 _health_loop 调用，即运行在 _health_task 协程内。
        因此绝不能调 disconnect()（会 cancel + await 自己导致死锁），
        只手动关闭 stack/session，再调 _establish 重建连接。
        """
        for attempt in range(max_retries):
            wait = 2 ** attempt  # 1s, 2s, 4s
            await asyncio.sleep(wait)
            try:
                # 关闭旧连接资源（不 cancel health_task）
                if self._stack is not None:
                    try:
                        await self._stack.aclose()
                    except Exception:
                        pass
                    self._stack = None
                self._session = None
                # 重建连接（不创建新 health_task）
                await self._establish()
                logger.info(f"MCP server {self.config.name} 重连成功")
                return
            except Exception as e:
                logger.error(
                    f"MCP server {self.config.name} 重连失败 (attempt {attempt+1}): {e}"
                )
        self._healthy = False

    async def disconnect(self) -> None:
        self._running = False
        if self._health_task:
            self._health_task.cancel()
            try:
                await self._health_task
            except asyncio.CancelledError:
                pass
            self._health_task = None
        if self._stack is not None:
            try:
                await self._stack.aclose()
            except Exception as e:
                # anyio cancel scope / stdio 子进程清理错误在退出时无害
                logger.debug(
                    f"MCP server {self.config.name} aclose 清理（可忽略）: {e}"
                )
        self._session = None
        self._stack = None
        self._tools = []
        self._healthy = False
        logger.info(f"MCP server {self.config.name} 已断开")

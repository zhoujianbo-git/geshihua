"""MCP 调度中心

管理多个 MCP server 连接，提供统一的工具调用接口。
Agent 只需认 dispatch_center，无需关心工具在哪个 server。
"""
from __future__ import annotations

import asyncio
import time
from typing import Any, Callable, Optional

from config.log_config import get_logger
from core.exceptions import (
    MCPPermissionDeniedError, MCPToolNotFoundError,
)
from mcp_core.config import MCPTracingConfig
from mcp_core.mcp_client import MCPClient
from mcp_core.server_config import ServerConfig, load_server_configs, load_acl
from mcp_core.tool_cache import ToolCache, make_key
from mcp_core.tracing import CallTracer, ToolCallRecord

logger = get_logger("mcp.dispatch")


def _summarize(result: Any, max_len: int = 200) -> str:
    """生成结果摘要，超长截断"""
    s = repr(result)
    return s[:max_len] + ("..." if len(s) > max_len else "")


def _truncate_params(params: dict, max_keys: int = 20) -> dict:
    """截断参数字典，避免参数过多导致日志膨胀"""
    if len(params) <= max_keys:
        return params
    return {k: params[k] for k in list(params)[:max_keys]}


class MCPDispatchCenter:
    """MCP 调度中心"""

    def __init__(
        self,
        configs: list[ServerConfig],
        acl: Optional[dict[str, list[str]]] = None,
        *,
        client_factory: Optional[Callable[[ServerConfig], MCPClient]] = None,
        tracing_cfg: Optional[MCPTracingConfig] = None,
    ):
        self._configs = configs
        self._client_factory = client_factory or (lambda cfg: MCPClient(cfg))
        self._clients: dict[str, MCPClient] = {}
        self._tool_registry: dict[str, MCPClient] = {}  # "order.get_order" → client
        self._acl: dict[str, set[str]] = {
            agent: set(tools) for agent, tools in (acl or {}).items()
        }
        # 每个 server 一个缓存（按 config.cache 配置）
        self._caches: dict[str, ToolCache] = {}
        for cfg in configs:
            if cfg.cache.enabled:
                self._caches[cfg.name] = ToolCache(
                    ttl=cfg.cache.ttl_seconds,
                    max_entries=cfg.cache.max_entries,
                )
        self._cacheable: dict[str, set[str]] = {
            cfg.name: set(cfg.cache.cacheable_tools) for cfg in configs
        }
        # session_id 用于 trace_id 复用；由外部（如 graph/session）注入
        self._session_id: str = ""
        # tracing
        self._tracer = CallTracer(
            enabled=tracing_cfg.enabled if tracing_cfg else False,
            log_dir=tracing_cfg.log_dir if tracing_cfg else "logs/mcp_call",
            sample_rate=tracing_cfg.sample_rate if tracing_cfg else 1.0,
        )
        # 灰度重载
        self._reload_lock = asyncio.Lock()
        # registry 读写锁：保护 _tool_registry / _clients 在 call_tool 读与 reload 写之间的并发安全
        # （asyncio 单线程下 dict 操作本身原子，此锁为防御性 + 明确临界区语义）
        self._registry_lock = asyncio.Lock()
        self._closed_clients: list[MCPClient] = []
        self._last_old_client: Optional[MCPClient] = None
        self._drain_task: Optional[asyncio.Task] = None
        self._drain_tasks: list[asyncio.Task] = []

    @classmethod
    def from_config(cls, path: str = "mcp_core/mcp_config.yaml") -> "MCPDispatchCenter":
        """从 yaml 配置创建（enabled=False 的 server 会被过滤）"""
        configs = load_server_configs(path)
        acl = load_acl(path)
        return cls(configs, acl=acl)

    async def start(self) -> None:
        """连接所有 enabled server，发现工具，构建注册表

        单个 server 连接失败不阻塞其他，仅记日志。
        """
        for cfg in self._configs:
            client = self._client_factory(cfg)
            try:
                await client.connect()
                self._clients[cfg.name] = client
                for tool in await client.list_tools():
                    self._tool_registry[f"{cfg.name}.{tool.name}"] = client
                logger.info(f"MCP server {cfg.name} 注册成功，工具数 {len(await client.list_tools())}")
            except Exception as e:
                logger.error(f"MCP server {cfg.name} 启动失败，跳过: {e}")

    async def call_tool(self, full_name: str, params: dict, *, agent_name: str = "") -> Any:
        """调用工具

        Args:
            full_name: 工具全名，格式 "server_name.tool_name"
            params: 工具参数
            agent_name: 调用方 Agent 名（用于 ACL 校验）
        """
        start = time.perf_counter()
        status = "success"
        error_msg = ""
        try:
            # ACL 校验（支持通配符：'order.*' 前缀匹配、'*' 全部允许；未配置的 agent 默认放行）
            if agent_name and agent_name in self._acl:
                if not self._is_tool_allowed(full_name, self._acl[agent_name]):
                    raise MCPPermissionDeniedError(
                        f"Agent {agent_name} 无权调用 {full_name}",
                        agent_name=agent_name,
                        tool_name=full_name,
                    )

            # 读 registry（加锁，避免与 reload 并发写撕裂；锁粒度最小，不在 await 时持有）
            async with self._registry_lock:
                client = self._tool_registry.get(full_name)
            if client is None:
                raise MCPToolNotFoundError(full_name)

            server_name, tool_name = full_name.split(".", 1)
            cache = self._caches.get(server_name)
            cacheable_tools = self._cacheable.get(server_name, set())
            is_cacheable = cache is not None and tool_name in cacheable_tools

            # 读缓存
            if is_cacheable:
                key = make_key(full_name, params)
                cached = cache.get(key)
                if cached is not None:
                    logger.debug(f"MCP 缓存命中: {full_name}")
                    self._record_trace(full_name, agent_name, params, "hit",
                                       start, "success", "")
                    return cached

            # 实际调用
            result = await client.call_tool(tool_name, params)

            # 写缓存 / 失效缓存
            if is_cacheable:
                cache.set(key, result)
            elif cache is not None:
                # 写工具：失效该 server 所有缓存
                cache.invalidate(f"{server_name}.*")

            summary = _summarize(result)
            self._record_trace(full_name, agent_name, params, summary,
                               start, "success", "")
            return result
        except Exception as e:
            status = "error"
            error_msg = f"{type(e).__name__}: {e}"
            self._record_trace(full_name, agent_name, params, "",
                               start, status, error_msg)
            raise

    def _record_trace(self, full_name: str, agent_name: str, params: dict,
                      summary: str, start: float, status: str,
                      error_msg: str) -> None:
        """记录一次工具调用到 tracer"""
        duration_ms = (time.perf_counter() - start) * 1000
        self._tracer.record(ToolCallRecord(
            trace_id=self._session_id or "-",
            tool_name=full_name,
            agent_name=agent_name,
            params=_truncate_params(params),
            result_summary=summary,
            duration_ms=round(duration_ms, 3),
            status=status,
            error=error_msg,
        ))

    def get_stats(self) -> dict[str, dict[str, Any]]:
        """返回按 tool_name 聚合的调用统计"""
        return self._tracer.get_stats()

    def list_tools(self) -> list[str]:
        return list(self._tool_registry.keys())

    def set_agent_acl(self, agent_name: str, allowed_tools: list[str]) -> None:
        self._acl[agent_name] = set(allowed_tools)

    @staticmethod
    def _is_tool_allowed(full_name: str, allowed: set[str]) -> bool:
        """检查工具是否在 ACL 允许集合中

        支持三种规则：
          - 精确匹配：``order.get_order``
          - server 前缀通配：``order.*`` 匹配 ``order.`` 开头的任意工具
          - 全通配：``*`` 允许调用所有工具
        """
        if full_name in allowed:
            return True
        for pattern in allowed:
            if pattern == "*":
                return True
            if pattern.endswith(".*"):
                # 'order.*' → 前缀 'order.'，严格按 server 隔离
                if full_name.startswith(pattern[:-1]):
                    return True
        return False

    @property
    def clients(self) -> dict[str, MCPClient]:
        return dict(self._clients)

    async def reload(self, new_configs: list[str] | None = None) -> None:
        """灰度重载：新建 clients → 原子替换注册表 → 旧 client 后台 drain 关闭。

        不中断在途调用：注册表原子切到新 client 后，新请求自动走新 client；
        旧 client 标记为 draining（不再被注册表引用），等其 in_flight 归零
        或超时后再关闭。

        Args:
            new_configs: 若指定，则重载后仅保留这些 server（按 config 名）；
                         否则重载全部 server。ACL 与 cache 配置始终保留。
        """
        async with self._reload_lock:
            # 1. 确定目标 configs
            if new_configs is not None:
                target_cfgs = [c for c in self._configs if c.name in set(new_configs)]
            else:
                target_cfgs = list(self._configs)

            # 2. 新建 clients + 工具注册表
            new_clients: dict[str, MCPClient] = {}
            new_registry: dict[str, MCPClient] = {}
            for cfg in target_cfgs:
                try:
                    client = self._client_factory(cfg)
                    await client.connect()
                    new_clients[cfg.name] = client
                    for t in await client.list_tools():
                        new_registry[f"{cfg.name}.{t.name}"] = client
                except Exception as e:
                    logger.error(f"灰度重载: MCP server {cfg.name} 启动失败，跳过: {e}")

            # 3. 捕获旧 client（用于后台 drain）
            old_clients = dict(self._clients)

            # 4. 原子替换（_registry_lock 保护 registry 与 clients 写，避免与 call_tool 读撕裂）
            #    锁仅覆盖同步 dict 操作，不跨 await，杜绝死锁
            async with self._registry_lock:
                self._clients.clear()
                self._tool_registry.clear()
                self._clients.update(new_clients)
                self._tool_registry.update(new_registry)

            # 5. 后台 drain & close 旧 client（不阻塞 reload）
            if old_clients:
                self._last_old_client = next(iter(old_clients.values()), None)
                task = asyncio.create_task(self._drain_and_close(old_clients))
                self._drain_task = task
                self._drain_tasks.append(task)
            else:
                self._last_old_client = None

    async def _drain_and_close(
        self,
        clients: dict[str, MCPClient],
        *,
        timeout: float = 5.0,
        poll_interval: float = 0.05,
    ) -> None:
        """等待旧 client 在途调用（in_flight）归零或超时，然后关闭。

        Args:
            clients: 待 drain 的旧 client 集合。
            timeout: drain 超时秒数，超时后强制关闭（避免无限等待）。
            poll_interval: 轮询 in_flight 的间隔。
        """
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        while any(c.in_flight > 0 for c in clients.values()):
            if loop.time() >= deadline:
                pending = [n for n, c in clients.items() if c.in_flight > 0]
                logger.warning(
                    f"灰度重载 drain 超时 {timeout}s，强制关闭在途 client: {pending}"
                )
                break
            await asyncio.sleep(poll_interval)

        for name, client in clients.items():
            try:
                await client.disconnect()
                self._closed_clients.append(client)
            except Exception as e:
                logger.warning(f"灰度重载: 关闭旧 client {name} 失败: {e}")

    async def stop(self) -> None:
        """关闭所有连接"""
        for client in self._clients.values():
            try:
                await client.disconnect()
            except Exception as e:
                logger.error(f"断开 MCP client 失败: {e}")
        self._clients.clear()
        self._tool_registry.clear()
        # 等待后台 drain task 完成，避免任务泄漏
        for task in self._drain_tasks:
            if not task.done():
                try:
                    await task
                except Exception:
                    pass
        self._drain_tasks.clear()
        self._drain_task = None
        logger.info("MCP 调度中心已停止")

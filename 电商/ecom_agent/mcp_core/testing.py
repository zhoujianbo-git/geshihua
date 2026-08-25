"""MCP 测试夹具：MockMCPDispatchCenter + make_mock_dispatch

测试 Agent 时注入，避免启动真实 MCP 子进程。
接口与 MCPDispatchCenter 完全一致。
"""
from __future__ import annotations

from typing import Any, Awaitable, Callable, Optional

from core.exceptions import MCPPermissionDeniedError, MCPToolNotFoundError

# 工具全名 → 底层 client 方法名 的映射
_TOOL_METHOD_MAP: dict[str, dict[str, str]] = {
    "order": {
        "get_order": "get_order",
        "list_orders": "list_orders_by_user",  # 映射
        "update_status": "update_status",
    },
    "goods": {
        "get_goods": "get_goods",
        "search_goods": "search_goods",
        "check_stock": "get_stock",  # 映射
    },
    "n8n": {
        "trigger_workflow": "trigger_workflow",
    },
}


class MockMCPDispatchCenter:
    """测试用 MCP 调度中心 mock

    直接路由工具调用到底层 client 方法或自定义 handler，不走 MCP 协议。

    用法一（自定义 handler）：
        dc = MockMCPDispatchCenter({"order.get_order": my_async_fn})

    用法二（绑定底层 client，用 make_mock_dispatch 工厂）：
        dc = make_mock_dispatch(order_client=MockOrderClient())
    """

    def __init__(self, handlers: Optional[dict[str, Callable[..., Awaitable[Any]]]] = None):
        self._handlers: dict[str, Callable[..., Awaitable[Any]]] = dict(handlers or {})
        self._acl: dict[str, set[str]] = {}

    def register(self, full_name: str, handler: Callable[..., Awaitable[Any]]) -> None:
        self._handlers[full_name] = handler

    async def start(self) -> None:
        pass

    async def stop(self) -> None:
        pass

    async def call_tool(self, full_name: str, params: dict, *, agent_name: str = "") -> Any:
        if agent_name and agent_name in self._acl:
            if full_name not in self._acl[agent_name]:
                raise MCPPermissionDeniedError(
                    f"Agent {agent_name} 无权调用 {full_name}",
                    agent_name=agent_name,
                    tool_name=full_name,
                )
        handler = self._handlers.get(full_name)
        if handler is None:
            raise MCPToolNotFoundError(full_name)
        return await handler(**params)

    def list_tools(self) -> list[str]:
        return list(self._handlers.keys())

    def set_agent_acl(self, agent_name: str, allowed_tools: list[str]) -> None:
        self._acl[agent_name] = set(allowed_tools)


class _TracingMockClient:
    """tracing 集成测试用 mock client，绕过真实 MCP 协议

    直接按 tool_name 返回预设结果，或对指定 tool 抛异常，便于
    在不启动真实 server 的情况下验证 MCPDispatchCenter 的 trace 记录。
    """

    def __init__(
        self,
        results: dict[str, Any],
        fail_tool_name: Optional[str] = None,
    ):
        self._results = results
        self._fail_tool_name = fail_tool_name

    async def call_tool(self, name: str, params: dict) -> Any:
        if self._fail_tool_name and name == self._fail_tool_name:
            raise RuntimeError(f"模拟工具 {name} 执行失败")
        return self._results.get(name)


def make_mock_dispatch(
    order_client=None,
    goods_client=None,
    webhook_client=None,
    *,
    tracing_enabled: bool = False,
    log_dir: str = "logs/mcp_call",
    fail_tool: Optional[str] = None,
) -> Any:
    """构造调度中心 mock

    默认返回 ``MockMCPDispatchCenter``，绑定底层 client 方法到工具全名。

    当 ``tracing_enabled=True`` 时，构造真实 ``MCPDispatchCenter`` 并启用
    tracing（预注册 mock client，无需 start 即可调用），用于验证 trace 落盘
    与聚合统计。``fail_tool`` 指定形如 ``"order.create_order"`` 的工具全名，
    该工具调用时抛异常以验证错误路径 trace。
    """
    if tracing_enabled:
        # 延迟 import，避免非 tracing 场景下的循环依赖
        from mcp_core.config import MCPTracingConfig
        from mcp_core.dispatch_center import MCPDispatchCenter

        fail_tool_name = fail_tool.split(".", 1)[1] if fail_tool else None
        client = _TracingMockClient(
            results={
                "get_order": {"order_id": "A1"},
                "create_order": {"ok": True},
            },
            fail_tool_name=fail_tool_name,
        )
        tracing_cfg = MCPTracingConfig(
            enabled=True, log_dir=log_dir, sample_rate=1.0,
        )
        dc = MCPDispatchCenter([], tracing_cfg=tracing_cfg)
        # 预注册工具，免去 await start() 步骤
        dc._tool_registry["order.get_order"] = client
        dc._tool_registry["order.create_order"] = client
        return dc

    handlers: dict[str, Callable[..., Awaitable[Any]]] = {}
    if order_client is not None:
        for tool_name, method_name in _TOOL_METHOD_MAP["order"].items():
            handlers[f"order.{tool_name}"] = getattr(order_client, method_name)
    if goods_client is not None:
        for tool_name, method_name in _TOOL_METHOD_MAP["goods"].items():
            handlers[f"goods.{tool_name}"] = getattr(goods_client, method_name)
    if webhook_client is not None:
        for tool_name, method_name in _TOOL_METHOD_MAP["n8n"].items():
            handlers[f"n8n.{tool_name}"] = getattr(webhook_client, method_name)
    return MockMCPDispatchCenter(handlers)

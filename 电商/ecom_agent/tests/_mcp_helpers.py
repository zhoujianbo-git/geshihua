"""MCP 测试公用工具：FakeSession / fake_session_ctx / make_fake_session_factory

测试用 fake session 注入 MCPClient，避免启动真实子进程或网络连接。
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, Optional


class FakeSession:
    """模拟 mcp.ClientSession，不启动真实子进程

    用法：
        session = FakeSession(
            tools=[{"name": "get_order", "description": "查订单"}],
            call_results={"get_order": {"order_id": "ORD001"}},
        )
    """

    def __init__(
        self,
        tools: Optional[list[dict]] = None,
        call_results: Optional[dict[str, Any]] = None,
        *,
        fail_on_call: Optional[str] = None,
    ):
        self._tools = tools or []
        self._call_results = call_results or {}
        self._fail_on_call = fail_on_call
        self.initialized = False
        self.closed = False
        self.call_log: list[tuple[str, dict]] = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        self.closed = True

    async def initialize(self):
        self.initialized = True

    async def list_tools(self):
        return type("ToolsResult", (), {"tools": [type("Tool", (), t)() for t in self._tools]})()

    async def call_tool(self, name: str, args: dict):
        self.call_log.append((name, args))
        if self._fail_on_call == name:
            raise RuntimeError(f"模拟工具 {name} 执行失败")
        return self._call_results.get(name)

    async def ping(self):
        return True


@asynccontextmanager
async def fake_session_ctx(session: FakeSession):
    """yield 一个已就绪的 FakeSession，退出时关闭 session"""
    await session.__aenter__()
    try:
        yield session
    finally:
        await session.__aexit__(None, None, None)


def make_fake_session_factory(session: FakeSession):
    """返回 sync factory，其返回值为 async context manager yielding session

    用法：MCPClient(config, session_factory=make_fake_session_factory(session))
    """
    return lambda: fake_session_ctx(session)

"""端到端 MCP stdio 集成测试

真实启动 order_server 子进程，通过 MCPDispatchCenter 调用工具。
标记 e2e，默认不跑；本地验证：pytest tests/test_mcp_e2e.py -m e2e -v
"""
import pytest

from mcp_core.dispatch_center import MCPDispatchCenter
from mcp_core.server_config import ServerConfig

pytestmark = pytest.mark.e2e


async def test_real_stdio_order_get_order():
    cfg = ServerConfig(
        name="order",
        transport="stdio",
        command="python",
        args=["-m", "mcp_core.servers.order_server"],
        connect_timeout=10.0,
        tool_timeout=15.0,
    )
    dc = MCPDispatchCenter([cfg])
    await dc.start()
    try:
        assert "order.get_order" in dc.list_tools()
        result = await dc.call_tool("order.get_order", {"order_id": "ORD20240001"})
        assert result["order_id"] == "ORD20240001"
    finally:
        await dc.stop()

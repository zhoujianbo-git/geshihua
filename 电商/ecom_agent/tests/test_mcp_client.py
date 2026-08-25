"""MCPClient 测试：连接/发现/调用/断开/健康检查（用 FakeSession 注入）"""
import asyncio
from unittest.mock import patch

import pytest

from core.exceptions import MCPServerUnavailableError, MCPTimeoutError, MCPToolError
from mcp_core.circuit_breaker import CircuitBreaker
from mcp_core.mcp_client import MCPClient, ToolInfo
from mcp_core.server_config import CircuitBreakerConfig, ServerConfig
from tests._mcp_helpers import FakeSession, make_fake_session_factory


def _stdio_config(name="order"):
    return ServerConfig(name=name, transport="stdio", command="python", args=["-m", "mcp.servers.order_server"])


async def test_connect_and_list_tools():
    session = FakeSession(
        tools=[{"name": "get_order", "description": "查订单"}, {"name": "list_orders", "description": "列订单"}]
    )
    client = MCPClient(
        _stdio_config(),
        session_factory=make_fake_session_factory(session),
    )
    await client.connect()
    tools = await client.list_tools()
    assert len(tools) == 2
    assert tools[0].name == "get_order"
    assert isinstance(tools[0], ToolInfo)
    assert client.healthy is True
    await client.disconnect()


async def test_call_tool_returns_result():
    session = FakeSession(
        tools=[{"name": "get_order", "description": "查"}],
        call_results={"get_order": {"order_id": "ORD001", "status": "paid"}},
    )
    client = MCPClient(_stdio_config(), session_factory=make_fake_session_factory(session))
    await client.connect()
    result = await client.call_tool("get_order", {"order_id": "ORD001"})
    assert result["order_id"] == "ORD001"
    # 验证调用参数透传
    assert session.call_log[0] == ("get_order", {"order_id": "ORD001"})
    await client.disconnect()


async def test_call_tool_when_unhealthy_raises():
    client = MCPClient(_stdio_config(), session_factory=make_fake_session_factory(FakeSession()))
    # 未 connect，healthy=False
    with pytest.raises(MCPServerUnavailableError):
        await client.call_tool("get_order", {})


async def test_call_tool_wraps_execution_error():
    session = FakeSession(
        tools=[{"name": "get_order", "description": "查"}],
        fail_on_call="get_order",
    )
    client = MCPClient(_stdio_config(), session_factory=make_fake_session_factory(session))
    await client.connect()
    with pytest.raises(MCPToolError) as exc:
        await client.call_tool("get_order", {"order_id": "X"})
    assert "get_order" in str(exc.value)
    await client.disconnect()


async def test_disconnect_releases_session():
    session = FakeSession(tools=[])
    client = MCPClient(_stdio_config(), session_factory=make_fake_session_factory(session))
    await client.connect()
    await client.disconnect()
    assert session.closed is True
    assert client.healthy is False


async def test_health_check_returns_true_when_connected():
    session = FakeSession(tools=[])
    client = MCPClient(_stdio_config(), session_factory=make_fake_session_factory(session))
    await client.connect()
    assert await client.health_check() is True


async def test_health_check_returns_false_when_ping_fails():
    session = FakeSession(tools=[])

    async def _bad_ping():
        raise RuntimeError("ping failed")
    session.ping = _bad_ping

    client = MCPClient(_stdio_config(), session_factory=make_fake_session_factory(session))
    await client.connect()
    assert await client.health_check() is False


async def test_call_tool_blocked_when_circuit_open():
    session = FakeSession(tools=[{"name": "get_order", "description": ""}])
    client = MCPClient(_stdio_config(), session_factory=make_fake_session_factory(session))
    await client.connect()
    # 手动把熔断器打开
    client._breaker._state = "open"
    client._breaker._opened_at = float("inf")  # 永不过期
    with pytest.raises(MCPServerUnavailableError):
        await client.call_tool("get_order", {})


async def test_call_tool_records_success_on_breaker():
    session = FakeSession(
        tools=[{"name": "get_order", "description": ""}],
        call_results={"get_order": {"ok": True}},
    )
    client = MCPClient(_stdio_config(), session_factory=make_fake_session_factory(session))
    await client.connect()
    await client.call_tool("get_order", {})
    assert client._breaker.state == "closed"
    assert client._breaker._fail_count == 0


async def test_call_tool_records_failure_on_breaker():
    session = FakeSession(
        tools=[{"name": "get_order", "description": ""}],
        fail_on_call="get_order",
    )
    client = MCPClient(
        ServerConfig(name="x", transport="stdio", command="python", args=[], circuit_breaker=CircuitBreakerConfig(fail_threshold=2)),
        session_factory=make_fake_session_factory(session),
    )
    await client.connect()
    # 第一次失败
    with pytest.raises(MCPToolError):
        await client.call_tool("get_order", {})
    assert client._breaker._fail_count == 1
    assert client._breaker.state == "closed"
    # 第二次失败 → 达阈值 2 → open
    with pytest.raises(MCPToolError):
        await client.call_tool("get_order", {})
    assert client._breaker.state == "open"


async def test_call_tool_timeout_raises_mcp_timeout():
    async def _slow_call(name, args):
        await asyncio.sleep(10)
        return {}
    session = FakeSession(tools=[{"name": "get_order", "description": ""}])
    session.call_tool = _slow_call
    client = MCPClient(
        ServerConfig(name="x", transport="stdio", command="python", args=[], tool_timeout=0.05),
        session_factory=make_fake_session_factory(session),
    )
    await client.connect()
    with pytest.raises(MCPTimeoutError) as exc:
        await client.call_tool("get_order", {})
    assert exc.value.timeout == 0.05


async def test_reconnect_after_health_check_failure():
    """健康检查失败 → 触发重连 → 重连成功

    _reconnect 调 _establish 重建连接（不调 connect，避免 self-cancel）。
    """
    session = FakeSession(tools=[])
    call_count = {"establish": 0}

    original_establish = MCPClient._establish

    async def _spy_establish(self):
        call_count["establish"] += 1
        await original_establish(self)

    client = MCPClient(
        ServerConfig(name="x", transport="stdio", command="python", args=[], health_check_interval=0),
        session_factory=make_fake_session_factory(session),
    )
    await client.connect()

    # 模拟 ping 失败
    async def _bad_ping():
        raise RuntimeError("ping failed")
    session.ping = _bad_ping

    with patch.object(MCPClient, "_establish", _spy_establish):
        await client._reconnect(max_retries=3)

    assert call_count["establish"] >= 1
    assert client.healthy is True
    await client.disconnect()


async def test_health_loop_marks_needs_reconnect_not_direct_call():
    """health_loop ping 失败 → 只标记 _needs_reconnect，不调 _reconnect

    验证延迟重连机制：health_loop 标记，call_tool 时在主任务上下文执行重连。
    """
    session = FakeSession(tools=[{"name": "ping_tool"}])
    client = MCPClient(
        ServerConfig(name="x", transport="stdio", command="python", args=[], health_check_interval=0),
        session_factory=make_fake_session_factory(session),
    )
    await client.connect()
    assert client.healthy is True
    assert client._needs_reconnect is False

    # 模拟 ping 失败
    async def _bad_ping():
        raise RuntimeError("ping failed")
    session.ping = _bad_ping

    # 执行一次健康检查
    await client._check_once()

    # 验证标记已设，但没直接重连（_healthy=False, _needs_reconnect=True）
    assert client.healthy is False
    assert client._needs_reconnect is True


# ---------- _normalize_result 错误响应处理（A 计划修复）----------

class _FakeTextContent:
    def __init__(self, text: str) -> None:
        self.text = text


class _FakeCallToolResult:
    """模拟 MCP SDK 的 CallToolResult（含 isError 字段）

    注：mcp.types.CallToolResult 是 pydantic BaseModel，直接继承会触发
    pydantic 的 __setattr__ 拦截。改用 monkeypatch 把真实 CallToolResult
    替换成这个鸭子类（见下面 fixture），让 isinstance 检查通过。
    """

    def __init__(self, *, is_error: bool, text: str = "", structured: dict | None = None):
        self.isError = is_error
        self.content = [_FakeTextContent(text)] if text else []
        self.structuredContent = structured


class _FakeCallToolResultNoIsError:
    """模拟旧版 CallToolResult（无 isError 字段）"""

    def __init__(self, text: str = "") -> None:
        self.content = [_FakeTextContent(text)] if text else []
        self.structuredContent = None


@pytest.fixture
def patch_call_tool_result(monkeypatch):
    """把 mcp.types.CallToolResult 替换成 _FakeCallToolResult

    _normalize_result 内部用 `from mcp.types import CallToolResult`，
    所以必须改 mcp.types 模块的属性，不能改 mcp_core.mcp_client 模块的。
    """
    import mcp.types as mcp_types_mod
    monkeypatch.setattr(mcp_types_mod, "CallToolResult", _FakeCallToolResult)


async def test_normalize_result_error_response_raises(patch_call_tool_result):
    """MCP 错误响应（isError=True）应抛 MCPToolError，不能当成功数据返回

    回归 bug：之前 _normalize_result 把 isError=True 响应的 content[0].text
    当成"成功返回的字符串"返回，agent 收到 str 后调 .get() 崩溃。
    """
    config = _stdio_config()
    client = MCPClient(config)
    err_result = _FakeCallToolResult(is_error=True, text="订单不存在: ord22")

    with pytest.raises(MCPToolError) as exc_info:
        client._normalize_result(err_result)
    # 错误信息要包含原始错误文本
    assert "订单不存在" in str(exc_info.value) or "ord22" in str(exc_info.value)


async def test_normalize_result_success_structured(patch_call_tool_result):
    """正常响应（structuredContent 有值）→ 直接返回 dict"""
    config = _stdio_config()
    client = MCPClient(config)
    ok_result = _FakeCallToolResult(
        is_error=False,
        structured={"order_id": "ORD20240001", "amount": 299.0},
    )
    out = client._normalize_result(ok_result)
    assert out == {"order_id": "ORD20240001", "amount": 299.0}


async def test_normalize_result_success_text_json(patch_call_tool_result):
    """正常响应（content[0].text 是 JSON 字符串）→ 解析回 dict"""
    config = _stdio_config()
    client = MCPClient(config)
    ok_result = _FakeCallToolResult(
        is_error=False,
        text='{"order_id": "ORD20240001"}',
    )
    out = client._normalize_result(ok_result)
    assert out == {"order_id": "ORD20240001"}


async def test_normalize_result_success_text_plain(patch_call_tool_result):
    """正常响应（content[0].text 是普通字符串）→ 原样返回"""
    config = _stdio_config()
    client = MCPClient(config)
    ok_result = _FakeCallToolResult(is_error=False, text="纯文本消息")
    out = client._normalize_result(ok_result)
    assert out == "纯文本消息"


async def test_normalize_result_plain_dict_passthrough():
    """非 SDK 对象（dict/str）→ 直接返回，不检测 isError"""
    config = _stdio_config()
    client = MCPClient(config)
    assert client._normalize_result({"k": "v"}) == {"k": "v"}
    assert client._normalize_result("plain") == "plain"
    assert client._normalize_result([1, 2, 3]) == [1, 2, 3]
    await client.disconnect()

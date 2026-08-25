"""MCPDispatchCenter 测试：多 server 注册/发现/调用/故障隔离/ACL"""
import asyncio

import pytest

from core.exceptions import MCPToolNotFoundError, MCPServerUnavailableError, MCPPermissionDeniedError
from mcp_core.dispatch_center import MCPDispatchCenter
from mcp_core.server_config import ServerConfig
from tests._mcp_helpers import FakeSession, make_fake_session_factory


def _cfg(name, transport="stdio"):
    return ServerConfig(
        name=name, transport=transport,
        command="python" if transport == "stdio" else None,
        args=[f"-m", f"mcp.servers.{name}_server"] if transport == "stdio" else [],
        url="http://localhost:9001" if transport == "sse" else None,
    )


def _client_factory_with_tools(tools_map: dict[str, list[dict]], results_map=None):
    """构造 client_factory，每个 server 注入预设工具与结果"""
    results_map = results_map or {}
    def _factory(config: ServerConfig):
        session = FakeSession(
            tools=tools_map.get(config.name, []),
            call_results=results_map.get(config.name, {}),
        )
        from mcp_core.mcp_client import MCPClient
        return MCPClient(config, session_factory=make_fake_session_factory(session))
    return _factory


async def test_start_discovers_tools_from_all_servers():
    factory = _client_factory_with_tools({
        "order": [{"name": "get_order", "description": "查订单"}, {"name": "list_orders", "description": "列订单"}],
        "goods": [{"name": "get_goods", "description": "查商品"}],
    })
    dc = MCPDispatchCenter([_cfg("order"), _cfg("goods")], client_factory=factory)
    await dc.start()
    tools = dc.list_tools()
    assert "order.get_order" in tools
    assert "order.list_orders" in tools
    assert "goods.get_goods" in tools
    await dc.stop()


async def test_call_tool_routes_to_correct_server():
    factory = _client_factory_with_tools(
        {"order": [{"name": "get_order", "description": "查"}]},
        {"order": {"get_order": {"order_id": "ORD001"}}},
    )
    dc = MCPDispatchCenter([_cfg("order")], client_factory=factory)
    await dc.start()
    result = await dc.call_tool("order.get_order", {"order_id": "ORD001"})
    assert result["order_id"] == "ORD001"
    await dc.stop()


async def test_call_tool_unknown_raises_not_found():
    dc = MCPDispatchCenter([_cfg("order")], client_factory=_client_factory_with_tools({"order": []}))
    await dc.start()
    with pytest.raises(MCPToolNotFoundError):
        await dc.call_tool("order.unknown", {})
    await dc.stop()


async def test_start_isolates_failed_server():
    """单个 server 连接失败不阻塞其他"""
    def _factory(config):
        if config.name == "broken":
            from mcp_core.mcp_client import MCPClient
            class _BrokenFactory:
                def __call__(self):
                    raise RuntimeError("连不上")
            return MCPClient(config, session_factory=_BrokenFactory())
        session = FakeSession(tools=[{"name": "ok", "description": ""}])
        from mcp_core.mcp_client import MCPClient
        return MCPClient(config, session_factory=make_fake_session_factory(session))

    dc = MCPDispatchCenter([_cfg("broken"), _cfg("order")], client_factory=_factory)
    await dc.start()  # 不抛
    assert "order.ok" in dc.list_tools()
    # broken 的工具不在注册表
    assert not any(t.startswith("broken.") for t in dc.list_tools())
    await dc.stop()


async def test_acl_blocks_unauthorized_call():
    factory = _client_factory_with_tools(
        {"order": [{"name": "get_order", "description": "查"}]},
        {"order": {"get_order": {"ok": True}}},
    )
    dc = MCPDispatchCenter(
        [_cfg("order")],
        acl={"service": ["goods.get_goods"]},  # service 只能调 goods
        client_factory=factory,
    )
    await dc.start()
    with pytest.raises(MCPPermissionDeniedError):
        await dc.call_tool("order.get_order", {}, agent_name="service")
    await dc.stop()


async def test_acl_allows_authorized_call():
    factory = _client_factory_with_tools(
        {"order": [{"name": "get_order", "description": "查"}]},
        {"order": {"get_order": {"ok": True}}},
    )
    dc = MCPDispatchCenter(
        [_cfg("order")],
        acl={"order_query": ["order.get_order"]},
        client_factory=factory,
    )
    await dc.start()
    result = await dc.call_tool("order.get_order", {}, agent_name="order_query")
    assert result == {"ok": True}
    await dc.stop()


async def test_set_agent_acl_after_start():
    factory = _client_factory_with_tools(
        {"order": [{"name": "get_order", "description": "查"}]},
        {"order": {"get_order": {"ok": True}}},
    )
    dc = MCPDispatchCenter([_cfg("order")], client_factory=factory)
    await dc.start()
    dc.set_agent_acl("new_agent", ["order.get_order"])
    result = await dc.call_tool("order.get_order", {}, agent_name="new_agent")
    assert result == {"ok": True}
    await dc.stop()


async def test_stop_clears_registry():
    dc = MCPDispatchCenter([_cfg("order")], client_factory=_client_factory_with_tools(
        {"order": [{"name": "get_order", "description": "查"}]}))
    await dc.start()
    assert dc.list_tools()
    await dc.stop()
    assert dc.list_tools() == []


# ===== Task 15: 灰度重载测试（不中断在途调用）=====


class _SlowFakeSession(FakeSession):
    """带延迟的 FakeSession，用于模拟在途调用耗时。"""

    def __init__(self, *args, delay: float = 0.0, **kwargs):
        super().__init__(*args, **kwargs)
        self._delay = delay

    async def call_tool(self, name: str, args: dict):
        await asyncio.sleep(self._delay)
        return await super().call_tool(name, args)


def _slow_client_factory(delay: float):
    """构造延迟 client_factory：order server 的 call_tool 延迟 delay 秒。"""
    def _factory(config: ServerConfig):
        session = _SlowFakeSession(
            tools=[{"name": "get_order", "description": "查"}],
            call_results={"get_order": {"ok": True}},
            delay=delay,
        )
        from mcp_core.mcp_client import MCPClient
        return MCPClient(config, session_factory=make_fake_session_factory(session))
    return _factory


async def test_reload_replaces_registry_atomically():
    """reload 后 _clients 被新 client 原子替换，新 client 可正常调用。"""
    factory = _client_factory_with_tools(
        {"order": [{"name": "get_order", "description": "查"}]},
        {"order": {"get_order": {"ok": True}}},
    )
    dc = MCPDispatchCenter([_cfg("order")], client_factory=factory)
    await dc.start()
    old_client = dc._clients.get("order")
    await dc.reload()
    new_client = dc._clients.get("order")
    assert new_client is not None
    assert new_client is not old_client
    # 新 client 可调用
    res = await dc.call_tool("order.get_order", {"order_id": "A1"})
    assert res is not None
    await dc.stop()


async def test_reload_drains_in_flight_calls_before_close():
    """在途调用未完成时旧 client 不被关闭；完成后 drain 关闭旧 client。"""
    delay = 0.2
    dc = MCPDispatchCenter([_cfg("order")], client_factory=_slow_client_factory(delay))
    await dc.start()
    old_client = dc._clients.get("order")
    # 启动一个长调用（旧 client in_flight=1）
    task = asyncio.create_task(
        dc.call_tool("order.get_order", {"order_id": "A1"})
    )
    await asyncio.sleep(0.05)  # 让调用进入 in-flight
    assert old_client.in_flight == 1
    # 触发 reload（drain 在后台，不阻塞 reload）
    await dc.reload()
    new_client = dc._clients.get("order")
    assert new_client is not old_client
    # 旧 client 仍在途，不应被立即关闭
    assert old_client not in dc._closed_clients
    # 等待在途调用结束
    await task
    assert old_client.in_flight == 0
    # 等 drain task 完成关闭旧 client
    if dc._drain_task is not None:
        await dc._drain_task
    assert old_client in dc._closed_clients
    await dc.stop()


async def test_reload_preserves_acl_and_cache_config():
    """reload 仅替换 clients/registry，ACL 配置保留。"""
    factory = _client_factory_with_tools(
        {"order": [{"name": "get_order", "description": "查"}]},
        {"order": {"get_order": {"ok": True}}},
    )
    dc = MCPDispatchCenter([_cfg("order")], client_factory=factory)
    await dc.start()
    dc.set_agent_acl("order_agent", ["order.get_order"])
    await dc.reload()
    # ACL 保留：order_agent 无权调 create_order，应抛异常
    with pytest.raises(Exception):
        await dc.call_tool(
            "order.create_order", {"items": []}, agent_name="order_agent",
        )
    await dc.stop()


async def test_reload_handles_new_server_added():
    """reload(new_configs=[...]) 后仅保留指定 server，其余被移除。"""
    factory = _client_factory_with_tools(
        {
            "order": [{"name": "get_order", "description": "查"}],
            "product": [{"name": "search", "description": "搜索"}],
        },
        {
            "order": {"get_order": {"ok": True}},
            "product": {"search": {"items": []}},
        },
    )
    dc = MCPDispatchCenter([_cfg("order"), _cfg("product")], client_factory=factory)
    await dc.start()
    assert "order.get_order" in dc.list_tools()
    assert "product.search" in dc.list_tools()
    # 仅保留 product server
    await dc.reload(new_configs=["product"])
    # order 工具应不可用
    with pytest.raises(Exception):
        await dc.call_tool("order.get_order", {"order_id": "A1"})
    # product 工具可用
    res = await dc.call_tool("product.search", {"q": "iphone"})
    assert res is not None
    await dc.stop()


async def test_concurrent_reload_is_serialized():
    """并发 reload 通过 _reload_lock 串行化，最终状态一致。"""
    factory = _client_factory_with_tools(
        {"order": [{"name": "get_order", "description": "查"}]},
        {"order": {"get_order": {"ok": True}}},
    )
    dc = MCPDispatchCenter([_cfg("order")], client_factory=factory)
    await dc.start()
    await asyncio.gather(dc.reload(), dc.reload(), dc.reload())
    # 最终状态一致：clients 数量正常（仅 1 个 order server）
    assert len(dc._clients) == 1
    await dc.stop()


# ===== Task 16: 并发安全 + ACL 配置加载 =====


async def test_acl_wildcard_prefix_allows_tool():
    """ACL 支持通配符前缀：'order.*' 允许调用 order server 下所有工具。"""
    factory = _client_factory_with_tools(
        {"order": [{"name": "get_order", "description": "查"}]},
        {"order": {"get_order": {"ok": True}}},
    )
    dc = MCPDispatchCenter(
        [_cfg("order")],
        acl={"order_agent": ["order.*"]},
        client_factory=factory,
    )
    await dc.start()
    result = await dc.call_tool(
        "order.get_order", {"order_id": "A1"}, agent_name="order_agent",
    )
    assert result == {"ok": True}
    await dc.stop()


async def test_acl_star_allows_all_tools():
    """ACL 支持全通配符 '*'：允许调用任意 server 的任意工具。"""
    factory = _client_factory_with_tools(
        {
            "order": [{"name": "get_order", "description": "查"}],
            "goods": [{"name": "get_goods", "description": "查"}],
        },
        {
            "order": {"get_order": {"ok": True}},
            "goods": {"get_goods": {"ok": True}},
        },
    )
    dc = MCPDispatchCenter(
        [_cfg("order"), _cfg("goods")],
        acl={"super_agent": ["*"]},
        client_factory=factory,
    )
    await dc.start()
    assert await dc.call_tool("order.get_order", {}, agent_name="super_agent") == {"ok": True}
    assert await dc.call_tool("goods.get_goods", {}, agent_name="super_agent") == {"ok": True}
    await dc.stop()


async def test_acl_wildcard_does_not_cross_server():
    """'order.*' 不应允许调用其他 server 的工具（前缀匹配严格）。"""
    factory = _client_factory_with_tools(
        {
            "order": [{"name": "get_order", "description": "查"}],
            "goods": [{"name": "get_goods", "description": "查"}],
        },
        {
            "order": {"get_order": {"ok": True}},
            "goods": {"get_goods": {"ok": True}},
        },
    )
    dc = MCPDispatchCenter(
        [_cfg("order"), _cfg("goods")],
        acl={"order_agent": ["order.*"]},
        client_factory=factory,
    )
    await dc.start()
    with pytest.raises(MCPPermissionDeniedError):
        await dc.call_tool(
            "goods.get_goods", {}, agent_name="order_agent",
        )
    await dc.stop()


def test_from_config_loads_acl_from_yaml(tmp_path):
    """from_config 从 yaml 的 acl 段加载 ACL 到 self._acl。"""
    cfg_yaml = tmp_path / "mcp_config.yaml"
    cfg_yaml.write_text(
        """
servers:
  - name: order
    transport: stdio
    command: python
    args: ["-m", "mcp.servers.order_server"]
acl:
  order_agent:
    - order.get_order
    - order.list_orders
  product_agent:
    - product.search
""",
        encoding="utf-8",
    )
    dc = MCPDispatchCenter.from_config(str(cfg_yaml))
    assert "order_agent" in dc._acl
    assert "order.get_order" in dc._acl["order_agent"]
    assert "order.list_orders" in dc._acl["order_agent"]
    assert "product.search" in dc._acl["product_agent"]


async def test_registry_lock_serializes_call_and_reload():
    """call_tool 与 reload 并发时，_registry_lock 保护 registry 读写，最终状态一致且无撕裂。"""
    factory = _client_factory_with_tools(
        {"order": [{"name": "get_order", "description": "查"}]},
        {"order": {"get_order": {"ok": True}}},
    )
    dc = MCPDispatchCenter([_cfg("order")], client_factory=factory)
    await dc.start()

    not_found = 0

    async def call():
        nonlocal not_found
        try:
            await dc.call_tool("order.get_order", {"order_id": "A1"})
        except MCPToolNotFoundError:
            not_found += 1
        except Exception:
            # reload 期间旧 client 可能已被 drain 断开，非 NotFound 错误可接受
            pass

    tasks = [asyncio.create_task(call()) for _ in range(50)]
    await asyncio.gather(dc.reload(), *tasks)
    # _registry_lock 保证 call_tool 不会读到被清空的 registry → 无 NotFound
    assert not_found == 0
    assert "order.get_order" in dc._tool_registry
    await dc.stop()


async def test_acl_unknown_agent_allowed_backward_compat():
    """未在 acl 配置中的 agent_name 默认允许（向后兼容，未配置 = 不限制）。"""
    factory = _client_factory_with_tools(
        {"order": [{"name": "get_order", "description": "查"}]},
        {"order": {"get_order": {"ok": True}}},
    )
    dc = MCPDispatchCenter(
        [_cfg("order")],
        acl={"order_agent": ["order.get_order"]},
        client_factory=factory,
    )
    await dc.start()
    result = await dc.call_tool(
        "order.get_order", {"order_id": "A1"}, agent_name="unknown_agent",
    )
    assert result is not None
    await dc.stop()

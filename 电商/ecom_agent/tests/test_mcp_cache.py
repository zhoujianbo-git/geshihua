"""ToolCache + DispatchCenter 缓存集成测试"""
import asyncio
import pytest

from mcp_core.tool_cache import ToolCache, make_key
from mcp_core.dispatch_center import MCPDispatchCenter
from mcp_core.server_config import ServerConfig, CacheConfig
from tests._mcp_helpers import FakeSession, make_fake_session_factory


def test_cache_set_and_get():
    c = ToolCache(ttl=60, max_entries=10)
    c.set("k1", {"v": 1})
    assert c.get("k1") == {"v": 1}


def test_cache_miss_returns_none():
    c = ToolCache(ttl=60, max_entries=10)
    assert c.get("absent") is None


def test_cache_expires_after_ttl():
    c = ToolCache(ttl=0.01, max_entries=10)
    c.set("k1", "v")
    asyncio.run(asyncio.sleep(0.02))
    assert c.get("k1") is None


def test_cache_max_entries_evicts_oldest():
    c = ToolCache(ttl=60, max_entries=2)
    c.set("k1", 1)
    c.set("k2", 2)
    c.set("k3", 3)  # 应淘汰 k1
    assert c.get("k1") is None
    assert c.get("k2") == 2
    assert c.get("k3") == 3


def test_cache_invalidate_all():
    c = ToolCache(ttl=60, max_entries=10)
    c.set("k1", 1)
    c.set("k2", 2)
    c.invalidate("*")
    assert c.get("k1") is None
    assert c.get("k2") is None


def test_make_key_stable_for_same_params():
    k1 = make_key("order.get_order", {"order_id": "ORD001"})
    k2 = make_key("order.get_order", {"order_id": "ORD001"})
    assert k1 == k2


def test_make_key_differs_for_different_params():
    k1 = make_key("order.get_order", {"order_id": "ORD001"})
    k2 = make_key("order.get_order", {"order_id": "ORD002"})
    assert k1 != k2


async def test_dispatch_caches_cacheable_read_tool():
    """get_order 在 cacheable_tools 中，二次调用应命中缓存"""
    call_count = {"n": 0}
    session = FakeSession(
        tools=[{"name": "get_order", "description": ""}, {"name": "update_status", "description": ""}],
        call_results={"get_order": {"order_id": "ORD001"}, "update_status": {"ok": True}},
    )
    original_call = session.call_tool

    async def _counting_call(name, args):
        call_count["n"] += 1
        return await original_call(name, args)
    session.call_tool = _counting_call

    cfg = ServerConfig(
        name="order", transport="stdio", command="python", args=[],
        cache=CacheConfig(enabled=True, ttl_seconds=60, cacheable_tools=["get_order"]),
    )
    from mcp_core.mcp_client import MCPClient
    dc = MCPDispatchCenter(
        [cfg],
        client_factory=lambda c: MCPClient(c, session_factory=make_fake_session_factory(session)),
    )
    await dc.start()

    r1 = await dc.call_tool("order.get_order", {"order_id": "ORD001"})
    r2 = await dc.call_tool("order.get_order", {"order_id": "ORD001"})
    assert r1 == r2
    assert call_count["n"] == 1  # 只实际调了一次
    await dc.stop()


async def test_dispatch_invalidates_cache_on_write_tool():
    """update_status 不在 cacheable_tools，调用后应失效 get_order 缓存"""
    call_count = {"n": 0}
    session = FakeSession(
        tools=[{"name": "get_order", "description": ""}, {"name": "update_status", "description": ""}],
        call_results={"get_order": {"order_id": "ORD001", "status": "paid"}, "update_status": {"ok": True}},
    )
    original_call = session.call_tool

    async def _counting_call(name, args):
        # 只统计 get_order 调用次数（update_status 是写工具，不计入读调用计数）
        if name == "get_order":
            call_count["n"] += 1
        return await original_call(name, args)
    session.call_tool = _counting_call

    cfg = ServerConfig(
        name="order", transport="stdio", command="python", args=[],
        cache=CacheConfig(enabled=True, ttl_seconds=60, cacheable_tools=["get_order"]),
    )
    from mcp_core.mcp_client import MCPClient
    dc = MCPDispatchCenter(
        [cfg],
        client_factory=lambda c: MCPClient(c, session_factory=make_fake_session_factory(session)),
    )
    await dc.start()

    await dc.call_tool("order.get_order", {"order_id": "ORD001"})  # 实际调
    await dc.call_tool("order.get_order", {"order_id": "ORD001"})  # 缓存命中
    assert call_count["n"] == 1
    await dc.call_tool("order.update_status", {"order_id": "ORD001", "status": "shipped"})  # 写，失效
    await dc.call_tool("order.get_order", {"order_id": "ORD001"})  # 缓存已失效，重新调
    assert call_count["n"] == 2  # get_order 调了 2 次
    await dc.stop()

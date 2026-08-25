"""MockMCPDispatchCenter + make_mock_dispatch 测试"""
import pytest

from core.exceptions import MCPToolNotFoundError, MCPPermissionDeniedError
from mcp_core.testing import MockMCPDispatchCenter, make_mock_dispatch
from tools.mock.mock_order import MockOrderClient
from tools.mock.mock_goods import MockGoodsClient


async def test_mock_dispatch_call_order():
    order_client = MockOrderClient()
    dc = make_mock_dispatch(order_client=order_client)
    await dc.start()
    result = await dc.call_tool("order.get_order", {"order_id": "ORD20240001"})
    assert result["order_id"] == "ORD20240001"
    await dc.stop()


async def test_mock_dispatch_list_orders_maps_to_list_orders_by_user():
    dc = make_mock_dispatch(order_client=MockOrderClient())
    await dc.start()
    result = await dc.call_tool("order.list_orders", {"user_id": "U10001"})
    assert len(result) == 2
    assert result[0]["order_id"] == "ORD20240002"
    await dc.stop()


async def test_mock_dispatch_check_stock_maps_to_get_stock():
    dc = make_mock_dispatch(goods_client=MockGoodsClient())
    await dc.start()
    stock = await dc.call_tool("goods.check_stock", {"sku": "SKU-A01"})
    assert stock == 100
    await dc.stop()


async def test_mock_dispatch_unknown_tool_raises():
    dc = make_mock_dispatch(order_client=MockOrderClient())
    await dc.start()
    with pytest.raises(MCPToolNotFoundError):
        await dc.call_tool("order.unknown", {})
    await dc.stop()


async def test_mock_dispatch_acl():
    dc = make_mock_dispatch(order_client=MockOrderClient())
    dc.set_agent_acl("service", ["goods.get_goods"])
    await dc.start()
    with pytest.raises(MCPPermissionDeniedError):
        await dc.call_tool("order.get_order", {"order_id": "ORD20240001"}, agent_name="service")
    await dc.stop()


async def test_mock_dispatch_list_tools():
    dc = make_mock_dispatch(order_client=MockOrderClient(), goods_client=MockGoodsClient())
    await dc.start()
    tools = dc.list_tools()
    assert "order.get_order" in tools
    assert "order.list_orders" in tools
    assert "order.update_status" in tools
    assert "goods.get_goods" in tools
    assert "goods.search_goods" in tools
    assert "goods.check_stock" in tools
    await dc.stop()


async def test_mock_dispatch_custom_handler():
    async def _custom(x: int) -> dict:
        return {"doubled": x * 2}
    dc = MockMCPDispatchCenter({"math.double": _custom})
    await dc.start()
    result = await dc.call_tool("math.double", {"x": 5})
    assert result == {"doubled": 10}
    await dc.stop()

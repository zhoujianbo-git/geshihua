"""tools/mock 测试：MockOrderClient + MockGoodsClient"""
import pytest

from core.exceptions import ToolError
from tools.mock.mock_order import MockOrderClient, _MOCK_ORDERS_SEED
from tools.mock.mock_goods import MockGoodsClient, _MOCK_GOODS_SEED


# ========== MockOrderClient 测试 ==========

async def test_get_order_success():
    client = MockOrderClient()
    order = await client.get_order("ORD20240001")
    assert order["order_id"] == "ORD20240001"
    assert order["user_id"] == "U10001"
    assert order["status"] == "paid"
    assert order["amount"] == 299.00


async def test_get_order_returns_deep_copy():
    """返回的 dict 修改不影响内部数据"""
    client = MockOrderClient()
    order = await client.get_order("ORD20240001")
    order["status"] = "modified"
    order2 = await client.get_order("ORD20240001")
    assert order2["status"] == "paid"


async def test_get_order_not_found_raises():
    client = MockOrderClient()
    with pytest.raises(ToolError) as exc:
        await client.get_order("NOT_EXIST")
    assert "订单不存在" in str(exc.value)
    assert exc.value.tool_name == "mock_order"


async def test_get_order_empty_id_raises():
    client = MockOrderClient()
    with pytest.raises(ToolError):
        await client.get_order("")


async def test_list_orders_by_user_success():
    client = MockOrderClient()
    orders = await client.list_orders_by_user("U10001")
    assert len(orders) == 2
    # 倒序：ORD20240002 应在前
    assert orders[0]["order_id"] == "ORD20240002"
    assert orders[1]["order_id"] == "ORD20240001"


async def test_list_orders_by_user_empty_returns_empty_list():
    client = MockOrderClient()
    orders = await client.list_orders_by_user("UNKNOWN")
    assert orders == []


async def test_list_orders_by_user_empty_id_raises():
    client = MockOrderClient()
    with pytest.raises(ToolError):
        await client.list_orders_by_user("")


async def test_update_status_valid_transition():
    client = MockOrderClient()
    # pending -> paid (ORD20240003)
    updated = await client.update_status("ORD20240003", "paid")
    assert updated["status"] == "paid"
    # 再次查询确认落库
    order = await client.get_order("ORD20240003")
    assert order["status"] == "paid"


async def test_update_status_invalid_transition_raises():
    client = MockOrderClient()
    # paid -> pending 非法
    with pytest.raises(ToolError) as exc:
        await client.update_status("ORD20240001", "pending")
    assert "状态流转非法" in str(exc.value)


async def test_update_status_unknown_order_raises():
    client = MockOrderClient()
    with pytest.raises(ToolError):
        await client.update_status("NOT_EXIST", "paid")


async def test_update_status_empty_args_raise():
    client = MockOrderClient()
    with pytest.raises(ToolError):
        await client.update_status("", "paid")
    with pytest.raises(ToolError):
        await client.update_status("ORD20240001", "")


async def test_instances_are_isolated():
    """两个 client 实例互不影响"""
    c1 = MockOrderClient()
    c2 = MockOrderClient()
    await c1.update_status("ORD20240003", "paid")
    # c2 中的 ORD20240003 仍是 pending
    order = await c2.get_order("ORD20240003")
    assert order["status"] == "pending"


async def test_update_status_terminal_state_blocks():
    """refunded / cancelled 是终态，不能再改"""
    client = MockOrderClient(seed={
        "X1": {
            "order_id": "X1", "user_id": "U", "status": "cancelled",
            "amount": 0, "currency": "CNY", "items": [],
            "address": "", "logistics_no": "",
            "created_at": "2024-01-01 00:00:00",
        }
    })
    with pytest.raises(ToolError):
        await client.update_status("X1", "paid")


async def test_mock_orders_seed_unchanged():
    """模块级种子数据不应被任何实例操作修改"""
    before = _MOCK_ORDERS_SEED["ORD20240003"]["status"]
    client = MockOrderClient()
    await client.update_status("ORD20240003", "paid")
    assert _MOCK_ORDERS_SEED["ORD20240003"]["status"] == before


# ========== MockGoodsClient 测试 ==========

async def test_get_goods_success():
    client = MockGoodsClient()
    goods = await client.get_goods("SKU-A01")
    assert goods["sku"] == "SKU-A01"
    assert goods["name"] == "无线蓝牙耳机"
    assert goods["price"] == 299.00


async def test_get_goods_returns_deep_copy():
    client = MockGoodsClient()
    goods = await client.get_goods("SKU-A01")
    goods["stock"] = -1
    goods2 = await client.get_goods("SKU-A01")
    assert goods2["stock"] == 100


async def test_get_goods_not_found_raises():
    client = MockGoodsClient()
    with pytest.raises(ToolError) as exc:
        await client.get_goods("UNKNOWN")
    assert "商品不存在" in str(exc.value)
    assert exc.value.tool_name == "mock_goods"


async def test_get_goods_empty_sku_raises():
    client = MockGoodsClient()
    with pytest.raises(ToolError):
        await client.get_goods("")


async def test_search_goods_by_keyword_name():
    client = MockGoodsClient()
    result = await client.search_goods(keyword="键盘")
    assert len(result) == 1
    assert result[0]["sku"] == "SKU-B02"


async def test_search_goods_by_keyword_description():
    client = MockGoodsClient()
    # "降噪" 在 SKU-A01 的 description
    result = await client.search_goods(keyword="降噪")
    assert len(result) == 1
    assert result[0]["sku"] == "SKU-A01"


async def test_search_goods_keyword_case_insensitive():
    client = MockGoodsClient()
    result = await client.search_goods(keyword="KEYBOARD")
    assert len(result) == 0  # 商品名是中文


async def test_search_goods_by_category():
    client = MockGoodsClient()
    result = await client.search_goods(category="数码")
    assert len(result) == 2
    skus = {g["sku"] for g in result}
    assert skus == {"SKU-A01", "SKU-B02"}


async def test_search_goods_on_sale_only():
    client = MockGoodsClient()
    result = await client.search_goods(on_sale_only=True)
    # SKU-C01 已售罄，应被排除
    skus = {g["sku"] for g in result}
    assert "SKU-C01" not in skus
    assert len(result) == 3


async def test_search_goods_combined_filters():
    client = MockGoodsClient()
    result = await client.search_goods(category="配件", on_sale_only=True)
    skus = {g["sku"] for g in result}
    assert skus == {"SKU-B03"}


async def test_search_goods_no_match():
    client = MockGoodsClient()
    result = await client.search_goods(keyword="不存在的关键词")
    assert result == []


async def test_get_stock_success():
    client = MockGoodsClient()
    assert await client.get_stock("SKU-A01") == 100


async def test_get_stock_zero_for_sold_out():
    client = MockGoodsClient()
    assert await client.get_stock("SKU-C01") == 0


async def test_get_stock_unknown_raises():
    client = MockGoodsClient()
    with pytest.raises(ToolError):
        await client.get_stock("UNKNOWN")


async def test_goods_instances_are_isolated():
    c1 = MockGoodsClient()
    c2 = MockGoodsClient()
    c1._goods[0]["stock"] = 0  # 直接修改内部数据
    goods2 = await c2.get_goods("SKU-A01")
    assert goods2["stock"] == 100


async def test_mock_goods_seed_unchanged():
    before = _MOCK_GOODS_SEED[0]["stock"]
    client = MockGoodsClient()
    client._goods[0]["stock"] = -1
    assert _MOCK_GOODS_SEED[0]["stock"] == before

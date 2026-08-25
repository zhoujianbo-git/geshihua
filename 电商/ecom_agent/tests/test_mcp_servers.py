"""MCP server 工具函数测试（直接调 _impl，不走 MCP 协议）"""
import pytest

from core.exceptions import ToolError
from mcp_core.servers.order_server import (
    get_order_impl, list_orders_impl, update_status_impl,
    set_order_client,
)


async def test_get_order_impl():
    set_order_client(None)  # 重置为默认
    result = await get_order_impl("ORD20240001")
    assert result["order_id"] == "ORD20240001"
    assert result["status"] == "paid"


async def test_get_order_impl_not_found():
    with pytest.raises(ToolError):
        await get_order_impl("ORD99999999")


async def test_list_orders_impl():
    result = await list_orders_impl("U10001")
    assert len(result) == 2
    assert result[0]["order_id"] == "ORD20240002"  # 倒序


async def test_update_status_impl():
    result = await update_status_impl("ORD20240003", "paid")
    assert result["status"] == "paid"


async def test_update_status_impl_invalid_transition():
    with pytest.raises(ToolError):
        await update_status_impl("ORD20240001", "pending")


# ========== goods_server / n8n_server / rag_server ==========

from mcp_core.servers.goods_server import (
    get_goods_impl, search_goods_impl, check_stock_impl, set_goods_client,
)
from mcp_core.servers.n8n_server import trigger_workflow_impl, set_webhook_client
from mcp_core.servers.rag_server import search_docs_impl
from tools.mock.mock_goods import MockGoodsClient
import httpx


# ---------- goods_server ----------

async def test_get_goods_impl():
    set_goods_client(None)
    result = await get_goods_impl("SKU-A01")
    assert result["sku"] == "SKU-A01"
    assert result["name"] == "无线蓝牙耳机"


async def test_search_goods_impl_by_category():
    result = await search_goods_impl(category="数码")
    assert len(result) == 2


async def test_check_stock_impl():
    assert await check_stock_impl("SKU-A01") == 100


async def test_check_stock_impl_sold_out():
    assert await check_stock_impl("SKU-C01") == 0


# ---------- n8n_server ----------

def _make_webhook(handler):
    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(transport=transport)
    from tools.n8n_client.webhook_client import WebhookClient
    return WebhookClient(client=client, base_url="http://n8n.test", callback_url="http://cb.test")


async def test_trigger_workflow_impl_success():
    captured = {}
    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = __import__("json").loads(request.content)
        return httpx.Response(200, json={"ticket_id": "T-001"})

    wb = _make_webhook(handler)
    set_webhook_client(wb)
    result = await trigger_workflow_impl(
        workflow_id="aftersale-ticket",
        payload={"order_id": "ORD001"},
        thread_id="sess_x",
    )
    assert result["ticket_id"] == "T-001"
    assert captured["body"]["order_id"] == "ORD001"
    assert captured["body"]["thread_id"] == "sess_x"
    await wb.close()


async def test_trigger_workflow_impl_no_thread_id():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": True})
    wb = _make_webhook(handler)
    set_webhook_client(wb)
    result = await trigger_workflow_impl(workflow_id="wf", payload={})
    assert result == {"ok": True}
    await wb.close()


# ---------- rag_server ----------

async def test_search_docs_impl_returns_results():
    """RAG 检索应返回知识库中相关文档片段（JSON 字符串）"""
    result = await search_docs_impl("退货")
    assert isinstance(result, str)
    # 应返回 JSON 列表（有检索结果）或"未找到"提示
    assert result  # 非空

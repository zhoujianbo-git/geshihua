"""飞书多维表格台账写入测试（数据同步自动记账，无审批）

覆盖：记录字段映射（订单号/平台/状态中文/时间戳毫秒）、批量请求格式、
未配置跳过、写入失败不抛异常。
"""
import json
from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from feishu_sdk import ledger


def _orders():
    return [
        {
            "platform": "amazon", "platform_order_id": "ORD001", "sku": "SKU-A01",
            "qty": 2, "amount": 199.0, "currency": "USD",
            "order_time": "2026-08-07T10:00:00", "status": "shipped",
            "synced_at": "2026-08-08T08:00:00",
        },
        {
            "platform": "tiktok", "platform_order_id": "ORD002", "sku": "SKU-B02",
            "qty": 1, "amount": 89.5, "currency": "USD",
            "order_time": "2026-08-07T11:30:00", "status": "pending",
            "synced_at": "2026-08-08T08:00:00",
        },
    ]


def test_build_records_maps_fields():
    """字段映射：状态中文、金额、毫秒时间戳"""
    recs = ledger._build_records(_orders())
    assert len(recs) == 2
    f = recs[0]["fields"]
    assert f["订单号"] == "ORD001"
    assert f["平台"] == "amazon"
    assert f["SKU"] == "SKU-A01"
    assert f["数量"] == 2
    assert f["金额"] == 199.0
    assert f["币种"] == "USD"
    assert f["订单状态"] == "已发货"
    assert f["审批结果"] == "已同步"  # 统一后无审批
    assert isinstance(f["下单时间"], int) and f["下单时间"] > 0  # 毫秒
    assert recs[1]["fields"]["订单状态"] == "待发货"


@pytest.mark.asyncio
async def test_write_ledger_posts_batch_create(monkeypatch):
    """请求 URL / 鉴权 / body 格式正确"""
    captured = {}

    async def fake_post(url, headers=None, json=None):
        captured.update(url=url, headers=headers, json=json)
        return MagicMock(json=lambda: {"code": 0, "msg": "ok"})

    client = AsyncMock()
    client.__aenter__.return_value = client
    client.post = fake_post
    monkeypatch.setattr(ledger, "FEISHU_BITABLE_APP_TOKEN", "app_x", raising=False)
    monkeypatch.setattr(ledger, "FEISHU_BITABLE_TABLE_ID", "tbl_x", raising=False)

    from config.settings import get_settings
    s = get_settings()
    monkeypatch.setattr(s, "FEISHU_BITABLE_APP_TOKEN", "app_x")
    monkeypatch.setattr(s, "FEISHU_BITABLE_TABLE_ID", "tbl_x")

    async def fake_token():
        return "t-xxx"
    monkeypatch.setattr(ledger, "get_tenant_token", fake_token)

    with patch("httpx.AsyncClient", return_value=client):
        ok = await ledger.write_ledger(_orders(), day=date(2026, 8, 7))

    assert ok is True
    assert "bitable/v1/apps/app_x/tables/tbl_x/records/batch_create" in captured["url"]
    assert captured["headers"]["Authorization"] == "Bearer t-xxx"
    assert len(captured["json"]["records"]) == 2
    assert "fields" in captured["json"]["records"][0]


@pytest.mark.asyncio
async def test_write_ledger_skips_when_not_configured(monkeypatch):
    """未配置 app_token/table_id → 跳过，返回 False 且不发请求"""
    from config.settings import get_settings
    s = get_settings()
    monkeypatch.setattr(s, "FEISHU_BITABLE_APP_TOKEN", "")
    monkeypatch.setattr(s, "FEISHU_BITABLE_TABLE_ID", "")

    called = False

    async def fake_post(*a, **kw):
        nonlocal called
        called = True
        return MagicMock(json=lambda: {})

    client = AsyncMock()
    client.__aenter__.return_value = client
    client.post = fake_post
    with patch("httpx.AsyncClient", return_value=client):
        ok = await ledger.write_ledger(_orders())

    assert ok is False
    assert called is False


@pytest.mark.asyncio
async def test_write_ledger_failure_returns_false(monkeypatch):
    """写入失败（业务码非 0）→ 返回 False，不抛异常"""
    from config.settings import get_settings
    s = get_settings()
    monkeypatch.setattr(s, "FEISHU_BITABLE_APP_TOKEN", "app_x")
    monkeypatch.setattr(s, "FEISHU_BITABLE_TABLE_ID", "tbl_x")

    async def fake_token():
        return "t-xxx"
    monkeypatch.setattr(ledger, "get_tenant_token", fake_token)

    client = AsyncMock()
    client.__aenter__.return_value = client
    client.post = AsyncMock(return_value=MagicMock(json=lambda: {"code": 1254041, "msg": "not exist"}))
    with patch("httpx.AsyncClient", return_value=client):
        ok = await ledger.write_ledger(_orders())

    assert ok is False

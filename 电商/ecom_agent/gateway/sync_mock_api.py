"""供 n8n HTTP Request 节点拉取 mock 数据的路由

标准响应格式：
{
  "meta": { "platform", "data_type", "date", "count", "currency", "generated_at" },
  "data": [ ... ]
}
"""
from __future__ import annotations
from datetime import date, datetime, timedelta
from fastapi import APIRouter
from business.sync_data.loader import MockDataLoader
from config.log_config import get_logger

router = APIRouter(prefix="/api/sync/mock", tags=["sync-mock"])
logger = get_logger("sync.mock_api")


def _ok(platform: str, data_type: str, day: date, data: list[dict],
        currency: str = "USD") -> dict:
    """标准响应包装"""
    return {
        "meta": {
            "platform": platform,
            "data_type": data_type,
            "date": day.isoformat(),
            "count": len(data),
            "currency": currency,
            "generated_at": datetime.utcnow().isoformat(timespec="seconds"),
        },
        "data": data,
    }


@router.get("/{platform}/{kind}")
async def get_mock_data(platform: str, kind: str, day: str | None = None):
    """路径示例：
        /api/sync/mock/amazon/orders?day=2026-07-15
        /api/sync/mock/google_ads/spends
    """
    if day:
        d = date.fromisoformat(day)
    else:
        d = date.today() - timedelta(days=1)
    loader = MockDataLoader()
    if kind == "orders":
        data = loader.load_orders(d, platform=platform)
        return _ok(platform, "orders", d, data)
    elif kind == "payments":
        data = loader.load_payments(d, platform=platform)
        return _ok(platform, "payments", d, data)
    elif kind == "spends":
        data = loader.load_ad_spends(d, platform=platform)
        return _ok(platform, "spends", d, data)
    return {"error": f"unknown kind: {kind}"}

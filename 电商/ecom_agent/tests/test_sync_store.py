"""同步业务数据落库测试（打通查询闭环）

验证 store_sync_data 把 n8n 回调的订单/支付/广告写入 SQLite，
且按天幂等（重复调用不产生重复数据）。
"""
import pytest

from business.sync_data.db import init_db, get_db_session
from business.sync_data.models import SyncOrder, SyncPayment, SyncAdSpend
from business.sync_data.store import store_sync_data


@pytest.fixture(autouse=True)
def _db(tmp_path):
    init_db(str(tmp_path / "test.db"))


_ORDERS = [
    {"platform": "amazon", "platform_order_id": "ORD001", "sku": "SKU-A01",
     "qty": 2, "amount": 199.0, "currency": "USD",
     "order_time": "2026-08-05T10:00:00", "status": "shipped"},
    {"platform": "tiktok", "platform_order_id": "ORD002", "sku": "SKU-B02",
     "qty": 1, "amount": 89.5, "currency": "USD",
     "order_time": "2026-08-05T11:30:00", "status": "pending"},
]
_PAYMENTS = [
    {"platform": "erp", "platform_order_id": "ORD001", "amount": 199.0,
     "currency": "USD", "pay_time": "2026-08-05T10:05:00", "pay_method": "visa"},
]
_AD_SPENDS = [
    {"platform": "google_ads", "sku": "SKU-A01", "spend": 120.0,
     "clicks": 100, "impressions": 5000, "spend_date": "2026-08-05"},
]


def _counts():
    s = get_db_session()
    try:
        return {
            "orders": s.query(SyncOrder).count(),
            "payments": s.query(SyncPayment).count(),
            "ad_spends": s.query(SyncAdSpend).count(),
        }
    finally:
        s.close()


def test_store_sync_data_writes_all_tables():
    from datetime import date
    n = store_sync_data(_ORDERS, _PAYMENTS, _AD_SPENDS, day=date(2026, 8, 5))
    assert n == {"orders": 2, "payments": 1, "ad_spends": 1}
    assert _counts() == {"orders": 2, "payments": 1, "ad_spends": 1}


def test_store_sync_data_idempotent_per_day():
    """同一天重复落库 → 先删后插，不产生重复（幂等）"""
    from datetime import date
    store_sync_data(_ORDERS, _PAYMENTS, _AD_SPENDS, day=date(2026, 8, 5))
    store_sync_data(_ORDERS, _PAYMENTS, _AD_SPENDS, day=date(2026, 8, 5))
    assert _counts() == {"orders": 2, "payments": 1, "ad_spends": 1}


def test_store_sync_data_different_day_keeps_both():
    """不同日期互不影响"""
    from datetime import date
    store_sync_data(_ORDERS, _PAYMENTS, _AD_SPENDS, day=date(2026, 8, 5))
    # 换一天只落一条订单（用不同订单号避免唯一索引冲突）
    store_sync_data(
        [{**_ORDERS[0], "platform_order_id": "ORD003", "order_time": "2026-08-06T10:00:00"}],
        [], [], day=date(2026, 8, 6),
    )
    assert _counts()["orders"] == 3


def test_store_sync_data_empty():
    from datetime import date
    n = store_sync_data([], [], [], day=date(2026, 8, 5))
    assert n == {"orders": 0, "payments": 0, "ad_spends": 0}


def test_store_sync_data_aggregates_ad_spend_per_sku_day():
    """同一 SKU 一天多条广告记录 → 聚合为一条（spend/clicks/impressions 累加）"""
    from datetime import date
    ad_spends = [
        {"platform": "google_ads", "sku": "SKU-A01", "spend": 120.0,
         "clicks": 100, "impressions": 5000, "spend_date": "2026-08-05"},
        {"platform": "google_ads", "sku": "SKU-A01", "spend": 80.5,
         "clicks": 60, "impressions": 3000, "spend_date": "2026-08-05"},
        {"platform": "google_ads", "sku": "SKU-B02", "spend": 30.0,
         "clicks": 10, "impressions": 800, "spend_date": "2026-08-05"},
    ]
    n = store_sync_data([], [], ad_spends, day=date(2026, 8, 5))
    # 2 个 SKU → 聚合为 2 行
    assert n["ad_spends"] == 2
    s = get_db_session()
    try:
        rows = s.query(SyncAdSpend).order_by(SyncAdSpend.sku).all()
        assert len(rows) == 2
        a01 = next(r for r in rows if r.sku == "SKU-A01")
        assert a01.spend == 200.5   # 120 + 80.5
        assert a01.clicks == 160    # 100 + 60
        assert a01.impressions == 8000
    finally:
        s.close()

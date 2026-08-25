import pytest
from datetime import date
from business.reconcile.base import ReconcileDiff
from feishu_sdk.alert import save_diffs, push_diff_alert
from business.sync_data.db import init_db, get_db_session
from business.sync_data.models import ReconcileDiffRecord


def test_save_diffs(tmp_path):
    init_db(str(tmp_path / "test.db"))
    diffs = [
        ReconcileDiff(rule="order_vs_payment", platform="amazon", diff_key="O1",
                      diff_type="missing_payment", severity="high", detail={"reason":"test"}),
        ReconcileDiff(rule="ad_roas", platform="google_ads", diff_key="SKU-A01",
                      diff_type="low_roas", severity="medium", detail={"reason":"观察"}),
    ]
    count = save_diffs(diffs)
    assert count == 2
    session = get_db_session()
    recs = session.query(ReconcileDiffRecord).all()
    assert len(recs) == 2
    assert recs[0].severity == "high"
    session.close()


@pytest.mark.asyncio
async def test_push_alert_no_webhook(monkeypatch):
    from config.settings import get_settings
    monkeypatch.setattr(get_settings(), "FEISHU_WEBHOOK_URL", "")
    diffs = [ReconcileDiff(rule="x",platform="x",diff_key="x",diff_type="x",severity="high")]
    await push_diff_alert(diffs, day=date(2026,7,15))


@pytest.mark.asyncio
async def test_push_alert_low_no_call(monkeypatch):
    from config.settings import get_settings
    monkeypatch.setattr(get_settings(), "FEISHU_WEBHOOK_URL", "http://fake")
    diffs = [ReconcileDiff(rule="x",platform="x",diff_key="x",diff_type="x",severity="low")]
    called = []
    async def _fake_post(*a, **kw):
        called.append(1)
    import httpx
    monkeypatch.setattr(httpx.AsyncClient, "post", _fake_post)
    await push_diff_alert(diffs, day=date(2026,7,15))
    assert called == []

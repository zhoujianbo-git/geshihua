"""对账报告格式测试（文本 + 飞书卡片）

覆盖 build_sync_report 返回 text/card 双格式、卡片结构（header 变色、
指标字段、告警明细颜色、无 diff 场景、LLM 解读）。
"""
import pytest

from business.reconcile.base import ReconcileDiff
from feishu_sdk.alert import build_sync_report, _format_report_card


def _mk_diffs():
    return [
        ReconcileDiff(
            rule="order_vs_payment", platform="amazon", diff_key="ORD001",
            diff_type="missing_payment", expected=126.03, actual=0.0,
            severity="high", detail={"reason": "订单已生成但未收到支付"},
        ),
        ReconcileDiff(
            rule="ad_roas", platform="google_ads", diff_key="SKU-A01",
            diff_type="low_roas", expected=0.0, actual=0.0,
            severity="medium", detail={"reason": "ROAS=1.20 持平偏弱"},
        ),
    ]


_ORDERS = [{"platform": "amazon", "platform_order_id": "ORD001", "amount": 126.03}]
_PAYMENTS = []
_AD_SPENDS = [{"platform": "google_ads", "sku": "SKU-A01", "spend": 50.0, "clicks": 5, "impressions": 100, "spend_date": "2026-08-07"}]


@pytest.mark.asyncio
async def test_build_sync_report_returns_text_and_card(monkeypatch):
    """返回 dict 同时含 text 和 card，LLM 只调一次"""
    calls = []

    async def fake_llm(*a, **kw):
        calls.append(1)
        return "AI 解读：存在缺支付，建议核查"

    from feishu_sdk import alert as alert_mod
    monkeypatch.setattr(alert_mod, "_generate_llm_summary", fake_llm)

    from datetime import date
    report = await build_sync_report(_ORDERS, _PAYMENTS, _AD_SPENDS, _mk_diffs(), day=date(2026, 8, 7))

    assert isinstance(report["text"], str)
    assert "对账已完成" in report["text"]
    assert "AI 解读" in report["text"]
    assert isinstance(report["card"], dict)
    assert len(calls) == 1, "文本与卡片应共享一次 LLM 调用"


def test_format_report_card_red_header_with_high_diff():
    """有 high 差异 → header template=red，告警行红色标注"""
    card = _format_report_card({
        "day_str": "2026-08-07", "stats": {"orders": 1, "payments": 0, "ad_spends": 1,
                                           "orders_amount": 126.03, "payments_amount": 0.0,
                                           "ad_spend_total": 50.0},
        "high": _mk_diffs()[:1], "medium": _mk_diffs()[1:], "llm_summary": None,
    })
    assert card["header"]["template"] == "red"
    assert card["header"]["title"]["content"] == "2026-08-07 对账报告"
    # 指标字段 4 个
    fields = card["elements"][0]["fields"]
    assert len(fields) == 4
    assert any("订单数" in f["text"]["content"] for f in fields)
    # 告警行含 emoji 分级标记（筛选有 text 的 div，跳过 fields 块）
    alert_div = next(
        e for e in card["elements"]
        if e.get("tag") == "div" and isinstance(e.get("text"), dict) and "🔴" in e["text"]["content"]
    )
    assert "🔴 异常" in alert_div["text"]["content"]
    assert "🟠 观察" in alert_div["text"]["content"]


def test_format_report_card_green_when_no_diff():
    """无差异 → header template=green，无告警行"""
    card = _format_report_card({
        "day_str": "2026-08-07",
        "stats": {"orders": 1, "payments": 1, "ad_spends": 1,
                  "orders_amount": 100.0, "payments_amount": 100.0, "ad_spend_total": 10.0},
        "high": [], "medium": [], "llm_summary": None,
    })
    assert card["header"]["template"] == "green"
    contents = "".join(str(e) for e in card["elements"])
    assert "🔴" not in contents, "无差异时不应有告警行"


def test_format_report_card_includes_llm_summary():
    """有 LLM 解读 → 卡片底部 note 元素"""
    card = _format_report_card({
        "day_str": "2026-08-07",
        "stats": {"orders": 1, "payments": 0, "ad_spends": 1,
                  "orders_amount": 126.03, "payments_amount": 0.0, "ad_spend_total": 50.0},
        "high": [], "medium": _mk_diffs()[1:], "llm_summary": "建议优化广告投放策略",
    })
    notes = [e for e in card["elements"] if e.get("tag") == "note"]
    assert notes
    assert "建议优化广告投放策略" in notes[0]["elements"][0]["content"]

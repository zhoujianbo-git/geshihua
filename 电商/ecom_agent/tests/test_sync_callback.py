"""sync-collect 回调链路测试

覆盖：HumanInLoop pause/resume、callback 异步推送（HTTP/飞书私聊/群聊）、
对账引擎执行、LLM 失败降级、错误兜底。
"""
import pytest
from gateway.n8n_callback_api import N8nCallback, callback
from core.human_in_loop import HumanInLoop
from business.sync_data.db import init_db, get_db_session
from business.sync_data.models import ReconcileDiffRecord


@pytest.fixture(autouse=True)
def _init_db(tmp_path):
    init_db(str(tmp_path / "test.db"))


@pytest.fixture
def fake_hil(monkeypatch):
    """用本地 HumanInLoop 替换 callback_api.default_hil，保证测试隔离"""
    hil = HumanInLoop()
    import gateway.n8n_callback_api as cb_api
    monkeypatch.setattr(cb_api, "default_hil", hil)
    return hil


@pytest.fixture
def stub_externals(monkeypatch):
    """屏蔽所有外部 IO：build_sync_report / _generate_llm_summary / dialog._send_text / send_card
    build_sync_report 默认返回 stub 文本（避免真实 LLM 调用）
    """
    async def _no_op(*a, **kw):
        pass
    async def _reply_stub(*a, **kw):
        return {"text": "对账已完成 stub reply（包含 AI 解读）", "card": None}
    monkeypatch.setattr("gateway.n8n_callback_api.build_sync_report", _reply_stub)
    import feishu_sdk.dialog as dialog_mod
    monkeypatch.setattr(dialog_mod, "_send_text", _no_op)
    monkeypatch.setattr(dialog_mod, "send_card", _no_op)


def _patch_reply_with_llm_summary(monkeypatch, summary_text="LLM summary stub"):
    """覆盖 stub_externals 的 build_sync_report，让它返回 LLM 解读"""
    async def _reply_with_llm(*a, **kw):
        return {"text": f"【对账已完成 ✅】\n\n{summary_text}", "card": None}
    monkeypatch.setattr("gateway.n8n_callback_api.build_sync_report", _reply_with_llm)


# ──────────────────────────────────────────────
# 原有用例（精简保留）
# ──────────────────────────────────────────────

async def test_sync_callback_wakes_intervention():
    """HumanInLoop pause/resume 单元测试"""
    hil = HumanInLoop()
    intervention = hil.pause("test_session", "sync 测试", context={"foo": "bar"})
    hil.resume(intervention.id, approved=True, comment="test")
    req = hil.get(intervention.id)
    assert req.status == "approved"


# ──────────────────────────────────────────────
# 新增：callback 异步推送覆盖
# ──────────────────────────────────────────────

async def test_callback_sync_collect_http_writes_metadata(
    fake_hil, stub_externals
):
    """sync-collect 回调 + http 通道 → session.metadata["sync_real_result"] 被写入"""
    from gateway.session_mgr import session_mgr

    sid = "sess_test_http"
    session_mgr.update_session(sid, {
        "messages": [], "metadata": {}, "session_id": sid, "user_id": "U1"
    })

    intervention = fake_hil.pause(
        sid, "sync",
        context={
            "target_day": "2026-08-05",
            "dialog_channel": {"channel": "http"},
            "session_id": sid,
            "user_id": "U1",
        },
    )

    payload = N8nCallback(
        workflow_id="sync-collect",
        intervention_id=intervention.id,
        status="approved",
        result={"orders": [], "payments": [], "ad_spends": []},
    )

    resp = await callback(payload)
    assert resp["status"] == "ok"
    assert resp["channel"] == "http"

    # metadata 被写入，包含 LLM 解读 stub
    state = session_mgr.get_session(sid)
    assert state is not None
    sync_result = state["metadata"].get("sync_real_result")
    assert sync_result
    assert "对账已完成" in sync_result


async def test_callback_sync_collect_feishu_p2p_pushes(
    fake_hil, stub_externals, monkeypatch
):
    """sync-collect 回调 + feishu_p2p 通道 → dialog._send_text 用 open_id 推送"""
    import feishu_sdk.dialog as dialog_mod

    sid = "sess_test_p2p"
    intervention = fake_hil.pause(
        sid, "sync",
        context={
            "target_day": "2026-08-05",
            "dialog_channel": {
                "channel": "feishu_p2p",
                "open_id": "ou_test_p2p",
                "chat_id": "",
                "chat_type": "p2p",
            },
            "session_id": sid,
            "user_id": "U2",
        },
    )

    # 重新 monkeypatch _send_text 为可观察版本
    sent = []

    async def _capture(receive_id, text, *, receive_id_type="chat_id"):
        sent.append((receive_id, text, receive_id_type))
    monkeypatch.setattr(dialog_mod, "_send_text", _capture)

    payload = N8nCallback(
        workflow_id="sync-collect",
        intervention_id=intervention.id,
        status="approved",
        result={"orders": [], "payments": [], "ad_spends": []},
    )

    resp = await callback(payload)
    assert resp["status"] == "ok"
    assert resp["channel"] == "feishu_p2p"
    assert len(sent) == 1
    receive_id, text, rid_type = sent[0]
    assert receive_id == "ou_test_p2p"
    assert rid_type == "open_id"
    assert "对账已完成" in text


async def test_callback_sync_collect_feishu_group_pushes(
    fake_hil, stub_externals, monkeypatch
):
    """sync-collect 回调 + feishu_group 通道 → dialog._send_text 用 chat_id 推送"""
    import feishu_sdk.dialog as dialog_mod

    sid = "sess_test_group"
    intervention = fake_hil.pause(
        sid, "sync",
        context={
            "target_day": "2026-08-05",
            "dialog_channel": {
                "channel": "feishu_group",
                "open_id": "ou_test_g",
                "chat_id": "oc_test_group",
                "chat_type": "group",
            },
            "session_id": sid,
            "user_id": "U3",
        },
    )

    sent = []

    async def _capture(receive_id, text, *, receive_id_type="chat_id"):
        sent.append((receive_id, text, receive_id_type))
    monkeypatch.setattr(dialog_mod, "_send_text", _capture)

    payload = N8nCallback(
        workflow_id="sync-collect",
        intervention_id=intervention.id,
        status="approved",
        result={"orders": [], "payments": [], "ad_spends": []},
    )

    resp = await callback(payload)
    assert resp["status"] == "ok"
    assert resp["channel"] == "feishu_group"
    assert len(sent) == 1
    receive_id, text, rid_type = sent[0]
    assert receive_id == "oc_test_group"
    assert rid_type == "chat_id"


async def test_callback_sync_collect_missing_target_day(fake_hil, stub_externals):
    """sync-collect 回调 + context 缺 target_day → 返回 error"""
    intervention = fake_hil.pause(
        "s", "sync",
        context={"dialog_channel": {"channel": "http"}},  # 缺 target_day
    )
    payload = N8nCallback(
        workflow_id="sync-collect",
        intervention_id=intervention.id,
        status="approved",
        result={},
    )
    resp = await callback(payload)
    assert resp["status"] == "error"
    assert "target_day" in resp["msg"]


async def test_callback_sync_collect_intervention_not_found(
    fake_hil, stub_externals
):
    """sync-collect 回调 + intervention_id 不存在 → 返回 error"""
    payload = N8nCallback(
        workflow_id="sync-collect",
        intervention_id="nonexistent_id",
        status="approved",
        result={},
    )
    resp = await callback(payload)
    assert resp["status"] == "error"


async def test_callback_sync_collect_with_diffs_runs_reconcile(
    fake_hil, stub_externals
):
    """sync-collect 回调含 mock 数据（有差异）→ 跑对账 + save_diffs 落库"""
    sid = "sess_test_reconcile"
    intervention = fake_hil.pause(
        sid, "sync",
        context={
            "target_day": "2026-08-05",
            "dialog_channel": {"channel": "http"},
            "session_id": sid,
            "user_id": "U4",
        },
    )

    # 构造 mock 数据：1 个订单无支付 → missing_payment high diff
    payload = N8nCallback(
        workflow_id="sync-collect",
        intervention_id=intervention.id,
        status="approved",
        result={
            "orders": [
                {
                    "platform": "amazon", "platform_order_id": "O_DIFF",
                    "sku": "S1", "qty": 1, "amount": 10.0,
                    "status": "shipped", "order_time": "2026-08-05",
                    "currency": "USD",
                },
            ],
            "payments": [],  # 无支付 → 缺支付 high diff
            # ROAS = revenue/spend = 10/5 = 2.0 边界，不产生 diff（阈值 medium=2.0）
            "ad_spends": [
                {"platform": "google_ads", "sku": "S1", "spend": 5.0,
                 "clicks": 10, "impressions": 100, "spend_date": "2026-08-05"},
            ],
        },
    )

    resp = await callback(payload)
    assert resp["status"] == "ok"

    # 验证 save_diffs 落库：应有 1 条 missing_payment high diff
    session = get_db_session()
    try:
        recs = session.query(ReconcileDiffRecord).all()
        assert len(recs) >= 1
        assert any(r.diff_type == "missing_payment" for r in recs)
    finally:
        session.close()


async def test_callback_sync_collect_llm_failure_fallback(
    fake_hil, monkeypatch
):
    """build_sync_report 失败 → 降级为简短统计摘要，仍能推送"""
    from gateway.session_mgr import session_mgr
    import gateway.n8n_callback_api as cb_api

    # build_sync_report 抛异常（模拟 LLM + 模板构造都失败）
    async def _reply_raise(*a, **kw):
        raise RuntimeError("build reply failed")
    monkeypatch.setattr(cb_api, "build_sync_report", _reply_raise)

    import feishu_sdk.dialog as dialog_mod
    async def _no_send(*a, **kw):
        pass
    monkeypatch.setattr(dialog_mod, "_send_text", _no_send)

    sid = "sess_llm_fail"
    session_mgr.update_session(sid, {
        "messages": [], "metadata": {}, "session_id": sid, "user_id": "U5"
    })

    intervention = fake_hil.pause(
        sid, "sync",
        context={
            "target_day": "2026-08-05",
            "dialog_channel": {"channel": "http"},
            "session_id": sid,
            "user_id": "U5",
        },
    )

    payload = N8nCallback(
        workflow_id="sync-collect",
        intervention_id=intervention.id,
        status="approved",
        result={"orders": [], "payments": [], "ad_spends": []},
    )

    resp = await callback(payload)
    assert resp["status"] == "ok"

    state = session_mgr.get_session(sid)
    sync_result = state["metadata"]["sync_real_result"]
    # 降级统计摘要应被写入
    assert "对账已完成" in sync_result
    assert "订单数" in sync_result


async def test_push_by_channel_http_with_no_session_id_skips(monkeypatch):
    """_push_by_channel http 通道 + 无 session_id → 不写 metadata，不抛"""
    from gateway.n8n_callback_api import _push_by_channel
    # 不应抛异常
    await _push_by_channel({"channel": "http"}, "reply", "")
    # 验证：直接调用 ok 即可（logger.warning 已记录）


# ──────────────────────────────────────────────
# 飞书卡片优先推送（回调格式优化）
# ──────────────────────────────────────────────

async def test_callback_sync_collect_feishu_pushes_card(
    fake_hil, stub_externals, monkeypatch
):
    """feishu 通道 + build_sync_report 返回卡片 → 调 send_card 而非 _send_text"""
    import feishu_sdk.dialog as dialog_mod

    # 让 build_sync_report 返回卡片
    async def _reply_with_card(*a, **kw):
        return {
            "text": "对账已完成 stub",
            "card": {"header": {"template": "red", "title": {"tag": "plain_text", "content": "对账"}}},
        }
    monkeypatch.setattr("gateway.n8n_callback_api.build_sync_report", _reply_with_card)

    cards_sent = []
    texts_sent = []

    async def _capture_card(receive_id, card, *, receive_id_type="chat_id"):
        cards_sent.append((receive_id, card, receive_id_type))

    async def _capture_text(receive_id, text, *, receive_id_type="chat_id"):
        texts_sent.append((receive_id, text, receive_id_type))

    monkeypatch.setattr(dialog_mod, "send_card", _capture_card)
    monkeypatch.setattr(dialog_mod, "_send_text", _capture_text)

    sid = "sess_card"
    intervention = fake_hil.pause(
        sid, "sync",
        context={
            "target_day": "2026-08-05",
            "dialog_channel": {"channel": "feishu_p2p", "open_id": "ou_card", "chat_type": "p2p"},
            "session_id": sid,
            "user_id": "U6",
        },
    )

    payload = N8nCallback(
        workflow_id="sync-collect",
        intervention_id=intervention.id,
        status="approved",
        result={"orders": [], "payments": [], "ad_spends": []},
    )

    resp = await callback(payload)
    assert resp["status"] == "ok"
    assert len(cards_sent) == 1, "应优先发送卡片"
    assert texts_sent == [], "不应发送文本"
    receive_id, card, rid_type = cards_sent[0]
    assert receive_id == "ou_card"
    assert rid_type == "open_id"
    assert card["header"]["template"] == "red"


async def test_callback_sync_collect_feishu_card_failure_falls_back_to_text(
    fake_hil, stub_externals, monkeypatch
):
    """卡片发送失败 → 降级发送文本，用户仍能收到结果"""
    import feishu_sdk.dialog as dialog_mod

    async def _reply_with_card(*a, **kw):
        return {
            "text": "对账已完成 stub",
            "card": {"header": {"template": "green", "title": {"tag": "plain_text", "content": "对账"}}},
        }
    monkeypatch.setattr("gateway.n8n_callback_api.build_sync_report", _reply_with_card)

    texts_sent = []

    async def _bad_card(*a, **kw):
        raise RuntimeError("card api down")

    async def _capture_text(receive_id, text, *, receive_id_type="chat_id"):
        texts_sent.append((receive_id, text, receive_id_type))

    monkeypatch.setattr(dialog_mod, "send_card", _bad_card)
    monkeypatch.setattr(dialog_mod, "_send_text", _capture_text)

    sid = "sess_card_fb"
    intervention = fake_hil.pause(
        sid, "sync",
        context={
            "target_day": "2026-08-05",
            "dialog_channel": {"channel": "feishu_p2p", "open_id": "ou_fb", "chat_type": "p2p"},
            "session_id": sid,
            "user_id": "U7",
        },
    )

    payload = N8nCallback(
        workflow_id="sync-collect",
        intervention_id=intervention.id,
        status="approved",
        result={"orders": [], "payments": [], "ad_spends": []},
    )

    resp = await callback(payload)
    assert resp["status"] == "ok"
    assert len(texts_sent) == 1, "卡片失败后应降级为文本"
    assert texts_sent[0][0] == "ou_fb"

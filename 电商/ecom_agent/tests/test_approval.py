"""飞书审批 API 封装测试（方案 B）

覆盖：创建审批实例（mock httpx）、参数构造、失败降级、
     resolve_approval 回流处理（intervention 反查/唤醒/session/推送）。
"""
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from core.exceptions import ApprovalError
from core.human_in_loop import HumanInLoop, APPROVED, REJECTED
from feishu_sdk import approval


def _make_client():
    client = AsyncMock()
    client.__aenter__.return_value = client
    client.__aexit__.return_value = False
    return client


@pytest.mark.asyncio
async def test_create_approval_instance_success(monkeypatch):
    """创建审批实例成功 → 返回 instance_code，body 正确"""
    captured = {}

    async def fake_post(url, headers=None, json=None):
        captured.update(url=url, headers=headers, body=json)
        return MagicMock(
            json=lambda: {"code": 0, "data": {"instance_code": "appr_001"}},
            status_code=200,
        )

    client = _make_client()
    client.post = fake_post
    monkeypatch.setattr(approval, "get_tenant_token", AsyncMock(return_value="t-xxx"))
    with patch("httpx.AsyncClient", return_value=client):
        code = await approval.create_approval_instance(
            approval_code="code_x", user_id="ou_1",
            reason="退款", amount="299", order_id="ORD20240001",
        )

    assert code == "appr_001"
    assert captured["url"] == approval._APPROVAL_CREATE_URL
    assert captured["headers"]["Authorization"] == "Bearer t-xxx"
    assert captured["body"]["approval_code"] == "code_x"
    assert captured["body"]["open_id"] == "ou_1"
    # form 是 JSON 数组字符串（每元素含 id/type/value）
    form = json.loads(captured["body"]["form"])
    assert form == [
        {"id": "reason", "type": "textarea", "value": "退款"},
        {"id": "amount", "type": "number", "value": "299"},
        {"id": "order_id", "type": "input", "value": "ORD20240001"},
    ]


@pytest.mark.asyncio
async def test_create_approval_instance_missing_code():
    """未配置 approval_code → ApprovalError"""
    with pytest.raises(ApprovalError):
        await approval.create_approval_instance(approval_code="", user_id="ou_1", reason="x")


@pytest.mark.asyncio
async def test_create_approval_instance_missing_user():
    with pytest.raises(ApprovalError):
        await approval.create_approval_instance(approval_code="c", user_id="", reason="x")


@pytest.mark.asyncio
async def test_create_approval_instance_api_error(monkeypatch):
    """API 返回错误 → ApprovalError"""
    client = _make_client()
    client.post.return_value = MagicMock(
        json=lambda: {"code": 10001, "msg": "approval not found"}, status_code=400,
    )
    monkeypatch.setattr(approval, "get_tenant_token", AsyncMock(return_value="t-xxx"))
    with patch("httpx.AsyncClient", return_value=client):
        with pytest.raises(ApprovalError):
            await approval.create_approval_instance(
                approval_code="c", user_id="ou_1", reason="x"
            )


# ── resolve_approval：审批事件回流 ──

def _mk_ctx():
    hil = HumanInLoop()
    req = hil.pause("sess_1", "售后退款", context={
        "order_id": "ORD20240001", "reason": "退货",
        "feishu_instance_code": "appr_001",
    })
    return hil, req


@pytest.mark.asyncio
async def test_resolve_approval_approved(monkeypatch):
    """审批通过：唤醒 intervention + 写 session + 推售后群"""
    hil, req = _mk_ctx()
    # resolve_approval 内部从 core.human_in_loop import default_hil，这里 monkeypatch 模块级
    from core import human_in_loop as hil_mod
    monkeypatch.setattr(hil_mod, "default_hil", hil)

    pushed = {}
    session_state = None
    from gateway.session_mgr import session_mgr
    from core.state_schema import default_state
    sid = session_mgr.create_session(user_id="ou_1")
    req.thread_id = sid  # 关联到真实 session

    async def fake_push(msg):
        pushed["msg"] = msg

    from gateway import n8n_callback_api as cb
    monkeypatch.setattr(cb, "push_feishu", fake_push)

    await approval.resolve_approval("appr_001", status="APPROVED", operator_id="ou_op")

    # intervention 被唤醒为通过
    assert req.status == APPROVED
    # session 写入审批结果
    st = session_mgr.get_session(sid)
    approval_result = st["metadata"]["approval_result"]
    assert approval_result["status"] == "approved"
    assert approval_result["workflow_id"] == "feishu-approval"
    # 推送售后群
    assert "通过" in pushed["msg"]


@pytest.mark.asyncio
async def test_resolve_approval_rejected(monkeypatch):
    from core import human_in_loop as hil_mod
    from gateway import n8n_callback_api as cb
    from gateway.session_mgr import session_mgr

    hil, req = _mk_ctx()
    monkeypatch.setattr(hil_mod, "default_hil", hil)
    pushed = {}
    async def fake_push(msg):
        pushed["msg"] = msg
    monkeypatch.setattr(cb, "push_feishu", fake_push)

    sid = session_mgr.create_session(user_id="ou_1")
    req.thread_id = sid

    await approval.resolve_approval("appr_001", status="REJECTED")

    assert req.status == REJECTED
    st = session_mgr.get_session(sid)
    assert st["metadata"]["approval_result"]["status"] == "rejected"
    assert "拒绝" in pushed["msg"]


@pytest.mark.asyncio
async def test_resolve_approval_no_match(monkeypatch, caplog):
    """instance_code 未匹配 → 仅告警，不抛异常"""
    from core import human_in_loop as hil_mod
    from gateway import n8n_callback_api as cb

    monkeypatch.setattr(hil_mod, "default_hil", HumanInLoop())
    monkeypatch.setattr(cb, "push_feishu", AsyncMock())

    await approval.resolve_approval("appr_unknown", status="APPROVED")
    assert "未匹配" in caplog.text


@pytest.mark.asyncio
async def test_resolve_approval_no_instance():
    await approval.resolve_approval("", status="APPROVED")


# ── 审批状态枚举：PENDING 不误判 ──

@pytest.mark.asyncio
async def test_resolve_approval_pending_does_not_finish(monkeypatch):
    """PENDING（创建时推送）不改变 intervention 结果，避免误判拒绝"""
    from core import human_in_loop as hil_mod
    from core.human_in_loop import PENDING as HIL_PENDING

    hil, req = _mk_ctx()
    monkeypatch.setattr(hil_mod, "default_hil", hil)

    await approval.resolve_approval("appr_001", status="PENDING")
    # intervention 仍是 pending，未被标记拒绝
    assert req.status == HIL_PENDING


@pytest.mark.asyncio
async def test_resolve_approval_canceled_is_rejected(monkeypatch):
    """CANCELED（撤回）视为未通过"""
    from core import human_in_loop as hil_mod
    from gateway import n8n_callback_api as cb
    from gateway.session_mgr import session_mgr

    hil, req = _mk_ctx()
    monkeypatch.setattr(hil_mod, "default_hil", hil)
    async def fake_push(msg):
        pass
    monkeypatch.setattr(cb, "push_feishu", fake_push)
    sid = session_mgr.create_session(user_id="ou_1")
    req.thread_id = sid

    await approval.resolve_approval("appr_001", status="CANCELED")
    assert req.status == REJECTED

import pytest

from core.human_in_loop import (
    HumanInLoop, PendingIntervention,
    PENDING, APPROVED, REJECTED,
)
from core.exceptions import StateError


def test_pause_returns_pending_request():
    hil = HumanInLoop()
    req = hil.pause("t1", "大额退款审核")
    assert req.status == PENDING
    assert req.reason == "大额退款审核"
    assert req.thread_id == "t1"
    assert req.id.startswith("hi_")


def test_pause_with_context():
    hil = HumanInLoop()
    req = hil.pause("t1", "审核", context={"order_id": "O001", "amount": 9999})
    assert req.context["order_id"] == "O001"
    assert req.context["amount"] == 9999


def test_pause_empty_thread_id_raises():
    hil = HumanInLoop()
    with pytest.raises(StateError):
        hil.pause("", "原因")


def test_pause_empty_reason_raises():
    hil = HumanInLoop()
    with pytest.raises(StateError):
        hil.pause("t1", "")


def test_resume_approved():
    hil = HumanInLoop()
    req = hil.pause("t1", "审核")
    result = hil.resume(req.id, approved=True, comment="已核实")
    assert result.status == APPROVED
    assert result.review_comment == "已核实"
    assert result.resolved_at is not None


def test_resume_rejected():
    hil = HumanInLoop()
    req = hil.pause("t1", "审核")
    result = hil.resume(req.id, approved=False, comment="金额不符")
    assert result.status == REJECTED


def test_resume_nonexistent_raises():
    hil = HumanInLoop()
    with pytest.raises(StateError):
        hil.resume("nonexistent", approved=True)


def test_resume_twice_raises():
    hil = HumanInLoop()
    req = hil.pause("t1", "审核")
    hil.resume(req.id, approved=True)
    with pytest.raises(StateError):
        hil.resume(req.id, approved=False)


def test_list_pending_all():
    hil = HumanInLoop()
    hil.pause("t1", "审核1")
    hil.pause("t2", "审核2")
    pending = hil.list_pending()
    assert len(pending) == 2


def test_list_pending_by_thread():
    hil = HumanInLoop()
    hil.pause("t1", "审核1")
    hil.pause("t1", "审核2")
    hil.pause("t2", "审核3")
    pending = hil.list_pending(thread_id="t1")
    assert len(pending) == 2
    assert all(p.thread_id == "t1" for p in pending)


def test_list_pending_excludes_resolved():
    hil = HumanInLoop()
    req = hil.pause("t1", "审核")
    hil.resume(req.id, approved=True)
    assert len(hil.list_pending()) == 0


def test_list_by_thread():
    hil = HumanInLoop()
    hil.pause("t1", "审核1")
    hil.pause("t1", "审核2")
    records = hil.list_by_thread("t1")
    assert len(records) == 2


def test_cancel_pending():
    hil = HumanInLoop()
    req = hil.pause("t1", "审核")
    assert hil.cancel(req.id) is True
    assert req.status == REJECTED


def test_cancel_already_resolved_returns_false():
    hil = HumanInLoop()
    req = hil.pause("t1", "审核")
    hil.resume(req.id, approved=True)
    assert hil.cancel(req.id) is False


def test_get_returns_request():
    hil = HumanInLoop()
    req = hil.pause("t1", "审核")
    assert hil.get(req.id) is req


def test_get_nonexistent_returns_none():
    hil = HumanInLoop()
    assert hil.get("nonexistent") is None


def test_pause_saves_checkpoint_when_state_provided():
    from core.checkpoint_adapter import CheckpointAdapter
    adapter = CheckpointAdapter()
    hil = HumanInLoop(checkpoint=adapter)
    state = {"messages": ["hi"], "step": 1}
    hil.pause("t1", "审核", state=state)
    loaded = adapter.load("t1")
    assert loaded["handoff_to_human"] is True
    assert loaded["handoff_reason"] == "审核"


def test_to_dict_serializable():
    hil = HumanInLoop()
    req = hil.pause("t1", "审核", context={"x": 1})
    d = req.to_dict()
    assert d["id"] == req.id
    assert d["status"] == PENDING
    assert d["context"] == {"x": 1}

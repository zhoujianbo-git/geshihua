from langchain_core.messages import HumanMessage

from core.state_schema import EcomState, default_state


def test_default_state_has_required_fields():
    s = default_state(user_id="u1", session_id="s1")
    assert s["user_id"] == "u1"
    assert s["session_id"] == "s1"
    assert s["messages"] == []
    assert s["intent"] is None
    assert s["routed_agent"] is None
    assert s["risk_flag"] is False
    assert s["handoff_to_human"] is False
    assert s["cart"] == []


def test_default_state_includes_metadata():
    s = default_state(user_id="u", session_id="x")
    assert isinstance(s["metadata"], dict)


def test_state_accepts_messages():
    s: EcomState = default_state(user_id="u", session_id="s")
    s["messages"] = [HumanMessage("你好")]
    assert len(s["messages"]) == 1


def test_state_is_typeddict_with_messages():
    from typing import get_type_hints
    hints = get_type_hints(EcomState, include_extras=True)
    assert "messages" in hints

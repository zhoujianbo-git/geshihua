import pytest

from core.graph_factory import GraphFactory
from core.exceptions import StateError
from core.state_schema import EcomState, default_state


def _make_node(output_key: str, value):
    def node(state: EcomState) -> dict:
        return {output_key: value}
    return node


def test_register_and_list_nodes():
    f = GraphFactory()
    f.register_node("router", _make_node("intent", "service"))
    f.register_node("service", _make_node("routed_agent", "service"))
    assert set(f.list_nodes()) == {"router", "service"}


def test_register_node_empty_name_raises():
    f = GraphFactory()
    with pytest.raises(StateError):
        f.register_node("", _make_node("x", 1))


def test_unregister_node_removes_edges():
    f = GraphFactory()
    f.register_node("a", _make_node("x", 1))
    f.register_node("b", _make_node("x", 2))
    f.add_edge("a", "b")
    assert f.unregister_node("b") is True
    assert "b" not in f.list_nodes()
    assert ("a", "b") not in f.list_edges()


def test_set_entry_unregistered_raises():
    f = GraphFactory()
    with pytest.raises(StateError):
        f.set_entry("nonexistent")


def test_add_edge_unregistered_raises():
    f = GraphFactory()
    f.register_node("a", _make_node("x", 1))
    with pytest.raises(StateError):
        f.add_edge("a", "nonexistent")


def test_add_conditional_edge():
    f = GraphFactory()
    f.register_node("router", _make_node("intent", "service"))
    f.register_node("service", _make_node("routed", "service"))
    f.register_node("order", _make_node("routed", "order"))

    def router(state: EcomState) -> str:
        return state.get("intent", "service")

    f.add_conditional_edge("router", router, {"service": "service", "order": "order"})
    # 不抛异常即通过


def test_conditional_edge_invalid_target_raises():
    f = GraphFactory()
    f.register_node("router", _make_node("x", 1))
    with pytest.raises(StateError):
        f.add_conditional_edge("router", lambda s: "x", {"x": "nonexistent"})


def test_build_without_entry_raises():
    f = GraphFactory()
    f.register_node("a", _make_node("x", 1))
    with pytest.raises(StateError):
        f.build()


def test_build_without_nodes_raises():
    f = GraphFactory()
    with pytest.raises(StateError):
        f.build()


def test_build_compiles_and_runs():
    """端到端：构建简单 graph 并执行"""
    f = GraphFactory()

    def entry_node(state: EcomState) -> dict:
        return {"intent": "service"}

    def service_node(state: EcomState) -> dict:
        return {"routed_agent": "service"}

    f.register_node("entry", entry_node)
    f.register_node("service", service_node)
    f.set_entry("entry")
    f.add_edge("entry", "service")
    f.add_edge("service", "__end__")

    graph = f.build()
    assert graph is not None

    # 实际执行
    init_state = default_state(user_id="u1", session_id="s1")
    result = graph.invoke(init_state)
    assert result["intent"] == "service"
    assert result["routed_agent"] == "service"


def test_build_with_conditional_routing():
    """条件路由：根据 intent 分流"""
    f = GraphFactory()

    def router(state: EcomState) -> dict:
        return {"intent": "order"}

    def service_node(state: EcomState) -> dict:
        return {"routed_agent": "service"}

    def order_node(state: EcomState) -> dict:
        return {"routed_agent": "order"}

    def route_fn(state: EcomState) -> str:
        return state.get("intent", "service")

    f.register_node("router", router)
    f.register_node("service", service_node)
    f.register_node("order", order_node)
    f.set_entry("router")
    f.add_conditional_edge("router", route_fn, {"service": "service", "order": "order"})
    f.add_edge("service", "__end__")
    f.add_edge("order", "__end__")

    graph = f.build()
    init_state = default_state(user_id="u1", session_id="s1")
    result = graph.invoke(init_state)
    assert result["routed_agent"] == "order"


# ===== sync 路由测试 =====

from agents.路由Agent.intent_router import RouterAgent


class FakeLLM:
    """可预设回复的 LLM mock，匹配 BaseAgent 调用的 chat(messages) -> str 接口"""

    def __init__(self, responses=None):
        self.responses = list(responses) if responses else []
        self.calls = []

    async def chat(self, messages, **kwargs):
        self.calls.append(messages)
        return self.responses.pop(0) if self.responses else "mock reply"


async def test_router_routes_sync_intent():
    """LLM 判定 sync（对账）→ 路由到 sync，并记录 sync_action"""
    import json as _json
    router = RouterAgent(llm=FakeLLM(responses=[
        _json.dumps({"intent": "sync", "sync_action": "trigger", "target_day": None}, ensure_ascii=False)
    ]))
    state = {"messages": [{"role": "user", "content": "跑一下昨天对账"}]}
    result = await router.run(state)
    assert result["routed_agent"] == "sync"
    assert result["intent"] == "sync"
    assert result["metadata"]["intent_extract"]["sync_action"] == "trigger"


async def test_router_sync_keyword_wins_over_service():
    """广告/销售额类问题 → LLM 判定 sync（不被客服吞）"""
    import json as _json
    router = RouterAgent(llm=FakeLLM(responses=[
        _json.dumps({"intent": "sync", "sync_action": "query"}, ensure_ascii=False)
    ]))
    state = {"messages": [{"role": "user", "content": "查一下昨天广告销售额"}]}
    result = await router.run(state)
    assert result["routed_agent"] == "sync"


async def test_router_service_keyword_still_service():
    """配送时效类通用咨询仍归 service（回归保护，避免被 sync 误吞）"""
    router = RouterAgent(llm=FakeLLM(responses=[
        '{"intent": "service", "is_small_talk": false}'
    ]))
    state = {"messages": [{"role": "user", "content": "配送要多久"}]}
    result = await router.run(state)
    assert result["routed_agent"] == "service"


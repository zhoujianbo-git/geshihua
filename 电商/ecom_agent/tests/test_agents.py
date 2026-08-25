"""Agent 测试：base / router / service / order_query / aftersale / risk_control + 端到端图谱

使用 FakeLLM 注入，避免真实网络调用。
"""
import json
from typing import Any, Optional
from unittest.mock import AsyncMock

import httpx
import pytest

from agents.base_agent import BaseAgent, extract_order_id, _normalize_msg
from agents.路由Agent.intent_router import RouterAgent, INTENTS
from agents.客服Agent.customer_service import ServiceAgent
from agents.订单Agent.order_query import OrderQueryAgent
from agents.售后Agent.after_sale_service import AftersaleAgent, AFTERSALE_WORKFLOW_ID
from agents.风控Agent.risk_control import RiskControlAgent, LARGE_ORDER_THRESHOLD
from core.exceptions import MCPError
from core.graph_registry import build_graph, route_by_intent, end_node
from core.human_in_loop import HumanInLoop, PENDING, APPROVED
from core.state_schema import EcomState, default_state
from llm_adapter.llm_base import LLMBase
from mcp_core.testing import MockMCPDispatchCenter
from tools.mock.mock_order import MockOrderClient
from tools.mock.mock_goods import MockGoodsClient
from tools.n8n_client.webhook_client import WebhookClient


# ========== 测试用 Fake LLM ==========

class FakeLLM(LLMBase):
    """可预设回复的 LLM mock

    用法：
        llm = FakeLLM(responses=["service", "你好"])
        assert await llm.chat(...) == "service"
        assert await llm.chat(...) == "你好"
    """

    provider = "fake"

    def __init__(self, responses: Optional[list[str]] = None, *, default: str = ""):
        # 不调用 super().__init__ 避免触发 settings 加载
        self.api_key = "fake"
        self.model = "fake"
        self.base_url = "http://fake"
        self.temperature = 0.7
        self.max_tokens = 2048
        self.timeout = 30.0
        self.max_retries = 0
        self._responses = list(responses) if responses else []
        self._default = default
        self.calls: list[list[dict[str, str]]] = []

    async def chat(self, messages, *, temperature=None, max_tokens=None, **kwargs) -> str:
        self.calls.append(messages)
        if self._responses:
            return self._responses.pop(0)
        return self._default

    def count_tokens(self, messages) -> int:
        return sum(len(m.get("content", "")) for m in messages)


def _state_with_user_msg(text: str) -> EcomState:
    """构造含一条 user 消息的状态"""
    state = default_state(user_id="U_TEST", session_id="sess_test")
    state["messages"] = [{"role": "user", "content": text}]
    return state


# ========== extract_order_id 测试 ==========

def test_extract_order_id_normal():
    assert extract_order_id("查询订单 ORD20240001") == "ORD20240001"

def test_extract_order_id_lowercase():
    assert extract_order_id("ord20240002 的物流") == "ORD20240002"

def test_extract_order_id_no_match():
    assert extract_order_id("我想买耳机") is None

def test_extract_order_id_empty():
    assert extract_order_id("") is None
    assert extract_order_id(None) is None  # type: ignore[arg-type]

def test_extract_order_id_multiple_returns_first():
    assert extract_order_id("ORD20240001 和 ORD20240002") == "ORD20240001"


# ========== BaseAgent 测试 ==========

async def test_base_agent_last_user_message():
    llm = FakeLLM(default="reply")

    class DummyAgent(BaseAgent):
        name = "dummy"
        system_prompt = "test"
        async def run(self, state):
            return {}

    agent = DummyAgent(llm=llm)
    state = default_state(user_id="u", session_id="s")
    state["messages"] = [
        {"role": "user", "content": "first"},
        {"role": "assistant", "content": "reply1"},
        {"role": "user", "content": "second"},
    ]
    assert agent._last_user_message(state) == "second"


async def test_base_agent_chat_passes_system_and_history():
    llm = FakeLLM(default="reply")

    class DummyAgent(BaseAgent):
        name = "dummy"
        system_prompt = "你是助手"
        async def run(self, state):
            return {}

    agent = DummyAgent(llm=llm)
    state = default_state(user_id="u", session_id="s")
    state["messages"] = [
        {"role": "user", "content": "你好"},
        {"role": "assistant", "content": "你好呀"},
        {"role": "user", "content": "再见"},
    ]
    await agent._chat(state)

    messages = llm.calls[0]
    # 第一条是 system prompt
    assert messages[0]["role"] == "system"
    assert messages[0]["content"] == "你是助手"
    # 最后一条是 user "再见"
    assert messages[-1] == {"role": "user", "content": "再见"}


async def test_base_agent_chat_with_extra_context():
    llm = FakeLLM(default="reply")

    class DummyAgent(BaseAgent):
        name = "dummy"
        system_prompt = "你是助手"
        async def run(self, state):
            return {}

    agent = DummyAgent(llm=llm)
    state = default_state(user_id="u", session_id="s")
    state["messages"] = [{"role": "user", "content": "查询"}]
    await agent._chat(state, extra_context="订单数据: ...")

    messages = llm.calls[0]
    # 应有两条 system 消息
    system_msgs = [m for m in messages if m["role"] == "system"]
    assert len(system_msgs) == 2
    assert "订单数据" in system_msgs[1]["content"]


async def test_base_agent_call_tool_routes_via_mcp():
    """_call_tool 应通过 self.mcp 调用，并自动传 agent_name"""
    received = {}

    async def _handler(x):
        received["x"] = x
        received["agent_name_called"] = True
        return {"ok": x}

    mcp = MockMCPDispatchCenter({"math.double": _handler})

    class DummyAgent(BaseAgent):
        name = "dummy"
        system_prompt = "test"
        async def run(self, state):
            return {}

    agent = DummyAgent(llm=FakeLLM(default=""), mcp=mcp)
    result = await agent._call_tool("math.double", {"x": 5})
    assert result == {"ok": 5}
    assert received["x"] == 5


async def test_base_agent_call_tool_without_mcp_raises():
    class DummyAgent(BaseAgent):
        name = "dummy"
        system_prompt = "test"
        async def run(self, state):
            return {}

    agent = DummyAgent(llm=FakeLLM())
    with pytest.raises(MCPError):
        await agent._call_tool("order.get_order", {})


async def test_base_agent_call_tool_passes_agent_name():
    """_call_tool 自动传 agent_name=self.name 用于 ACL"""
    captured = {}

    class _SpyDispatch(MockMCPDispatchCenter):
        async def call_tool(self, full_name, params, *, agent_name=""):
            captured["agent_name"] = agent_name
            captured["full_name"] = full_name
            return {"ok": True}

    class DummyAgent(BaseAgent):
        name = "my_agent"
        system_prompt = "test"
        async def run(self, state):
            return {}

    agent = DummyAgent(llm=FakeLLM(), mcp=_SpyDispatch({}))
    await agent._call_tool("order.get_order", {"order_id": "X"})
    assert captured["agent_name"] == "my_agent"
    assert captured["full_name"] == "order.get_order"


# ========== RouterAgent 测试 ==========

def _intent_json(**kw):
    """构造 LLM 意图识别 JSON 输出"""
    d = {
        "intent": "service", "is_followup": False, "is_small_talk": False,
        "order_id": None, "sku": None, "target_day": None,
        "sync_action": None, "reason": "",
    }
    d.update(kw)
    return json.dumps(d, ensure_ascii=False)


# --- 确定性兜底（LLM 不可用时的最小回退） ---

def test_router_fallback_intent_entity():
    from core.intent_detector import fallback_intent
    assert fallback_intent("ORD20240001").intent == "order_query"
    assert fallback_intent("SKU-A01 有货吗").intent == "service"
    assert fallback_intent("你好").intent == "service"
    assert fallback_intent("").intent == "service"


# --- LLM 路由 ---

async def test_router_run_llm_intent():
    """LLM 输出意图 → 路由结果 + metadata 写入"""
    llm = FakeLLM(responses=[_intent_json(intent="aftersale", order_id="ORD20240001")])
    router = RouterAgent(llm=llm)
    state = _state_with_user_msg("我要退货，订单 ORD20240001")
    result = await router.run(state)
    assert result["intent"] == "aftersale"
    assert result["routed_agent"] == "aftersale"
    assert result["metadata"]["last_routed_agent"] == "aftersale"
    assert result["metadata"]["intent_extract"]["order_id"] == "ORD20240001"


async def test_router_run_sync_action_extracted():
    """sync 意图 + sync_action/target_day 提取到 metadata"""
    llm = FakeLLM(responses=[_intent_json(intent="sync", sync_action="trigger", target_day="2026-08-07")])
    router = RouterAgent(llm=llm)
    state = _state_with_user_msg("跑一下昨天对账")
    result = await router.run(state)
    ex = result["metadata"]["intent_extract"]
    assert ex["sync_action"] == "trigger"
    assert ex["target_day"] == "2026-08-07"


async def test_router_run_small_talk_marked():
    """寒暄 → intent=service + is_small_talk=true"""
    llm = FakeLLM(responses=[_intent_json(intent="service", is_small_talk=True)])
    router = RouterAgent(llm=llm)
    state = _state_with_user_msg("你好")
    result = await router.run(state)
    assert result["intent"] == "service"
    assert result["metadata"]["intent_extract"]["is_small_talk"] is True


async def test_router_run_followup_keeps_last_agent():
    """承接语 → LLM 判定 is_followup，intent 与上文一致"""
    llm = FakeLLM(responses=[_intent_json(intent="order_query", is_followup=True, order_id="ORD20240001")])
    router = RouterAgent(llm=llm)
    state = _state_with_user_msg("ORD20240001")
    state["metadata"] = {"last_routed_agent": "order_query"}
    result = await router.run(state)
    assert result["intent"] == "order_query"
    assert result["metadata"]["last_routed_agent"] == "order_query"


async def test_router_run_end_clears_context():
    """end → 清除 last_routed_agent"""
    llm = FakeLLM(responses=[_intent_json(intent="end")])
    router = RouterAgent(llm=llm)
    state = _state_with_user_msg("再见")
    state["metadata"] = {"last_routed_agent": "order_query"}
    result = await router.run(state)
    assert result["intent"] == "end"
    assert "last_routed_agent" not in result["metadata"]


# --- 承接快路（多轮优化）---

async def test_router_followup_skips_llm():
    """承接快路：上一轮 sync + 本轮含承接词 → 跳过 LLM 复用上轮 intent"""
    llm = FakeLLM(responses=["SHOULD_NOT_BE_USED"])  # 若 LLM 被调则测试失败
    router = RouterAgent(llm=llm)
    state = _state_with_user_msg("那个怎么样")
    state["metadata"] = {"last_routed_agent": "sync"}
    result = await router.run(state)
    assert result["intent"] == "sync"
    assert result["routed_agent"] == "sync"
    assert len(llm.calls) == 0  # LLM 没被调


async def test_router_followup_keyword_reference():
    """承接快路：引用上轮 assistant 回复里的 SKU → 复用上轮 intent"""
    llm = FakeLLM(responses=["SHOULD_NOT_BE_USED"])
    router = RouterAgent(llm=llm)
    state = default_state(user_id="U", session_id="s")
    state["messages"] = [
        {"role": "user", "content": "昨天销售"},
        {"role": "assistant", "content": "SKU-A01 销量 100 单"},
        {"role": "user", "content": "SKU-A01 的库存呢"},  # 引用上轮 SKU
    ]
    state["metadata"] = {"last_routed_agent": "sync"}
    result = await router.run(state)
    assert result["intent"] == "sync"
    assert len(llm.calls) == 0


async def test_router_followup_skipped_by_topic_switch():
    """话题切换词绕过承接快路 → 走 LLM 全意图识别"""
    llm = FakeLLM(responses=[_intent_json(intent="order_query")])
    router = RouterAgent(llm=llm)
    state = _state_with_user_msg("换我问下订单 ORD20240001")
    state["metadata"] = {"last_routed_agent": "sync"}
    result = await router.run(state)
    assert result["intent"] == "order_query"  # 走 LLM 切换领域
    assert len(llm.calls) == 1


async def test_router_followup_skipped_by_end_signal():
    """结束信号词绕过承接快路 → 走 LLM 识别为 end"""
    llm = FakeLLM(responses=[_intent_json(intent="end")])
    router = RouterAgent(llm=llm)
    state = _state_with_user_msg("拜拜")
    state["metadata"] = {"last_routed_agent": "sync"}
    result = await router.run(state)
    assert result["intent"] == "end"
    assert len(llm.calls) == 1


async def test_router_followup_skipped_for_service():
    """service 意图不承接（不在 _FOLLOWUP_INTENTS）→ 走 LLM"""
    llm = FakeLLM(responses=[_intent_json(intent="order_query")])
    router = RouterAgent(llm=llm)
    state = _state_with_user_msg("那个怎么样")
    state["metadata"] = {"last_routed_agent": "service"}  # service 不承接
    result = await router.run(state)
    assert result["intent"] == "order_query"
    assert len(llm.calls) == 1


async def test_router_run_llm_failure_falls_back():
    """LLM 异常 → 确定性兜底（纯 ORD → order_query）"""
    async def _boom(messages, **kw):
        raise RuntimeError("llm down")

    llm = FakeLLM()
    llm.chat = _boom
    router = RouterAgent(llm=llm)
    state = _state_with_user_msg("ORD20240001 到哪了")
    result = await router.run(state)
    assert result["intent"] == "order_query"


async def test_router_run_llm_when_no_rule_match():
    """无规则命中且 LLM 无有效 JSON → 兜底 service"""
    llm = FakeLLM()  # 默认返回 "mock reply"（不可解析）
    router = RouterAgent(llm=llm)
    state = _state_with_user_msg("帮我看看这个")
    result = await router.run(state)
    assert result["intent"] == "service"
    assert len(llm.calls) == 1


async def test_router_run_llm_garbage_falls_back_to_service():
    """LLM 输出不可解析 → 兜底 service"""
    llm = FakeLLM(responses=["乱七八糟的内容"])
    router = RouterAgent(llm=llm)
    state = _state_with_user_msg("随便说点啥")
    result = await router.run(state)
    assert result["intent"] == "service"


async def test_router_run_llm_variant_intent():
    """LLM 输出带意图变体（意图：order_query）也能归一化"""
    llm = FakeLLM(responses=["意图：order_query"])
    router = RouterAgent(llm=llm)
    state = _state_with_user_msg("ORD20240001 怎么样了")
    result = await router.run(state)
    assert result["intent"] == "order_query"


async def test_router_run_empty_message_falls_back_to_service():
    llm = FakeLLM()
    router = RouterAgent(llm=llm)
    state = default_state(user_id="u", session_id="s")
    state["messages"] = []
    result = await router.run(state)
    assert result["intent"] == "service"
    assert len(llm.calls) == 0


def test_router_normalize_intent_extracts_valid_tag():
    router = RouterAgent(llm=FakeLLM())
    assert router._normalize_intent("service") == "service"
    assert router._normalize_intent("  ORDER_QUERY  ") == "order_query"
    assert router._normalize_intent("意图是 aftersale") == "aftersale"
    assert router._normalize_intent("") == "service"
    assert router._normalize_intent("unknown") == "service"


# ========== ServiceAgent 测试 ==========

async def test_service_agent_returns_assistant_message():
    llm = FakeLLM(responses=["您好！我是客服助手小E"])
    agent = ServiceAgent(llm=llm)
    state = _state_with_user_msg("你好")
    result = await agent.run(state)

    assert "messages" in result
    msg = result["messages"][0]
    assert msg["role"] == "assistant"
    assert msg["content"] == "您好！我是客服助手小E"


async def test_service_agent_passes_system_prompt():
    llm = FakeLLM(default="回复")
    agent = ServiceAgent(llm=llm)
    state = _state_with_user_msg("推荐耳机")
    await agent.run(state)
    messages = llm.calls[0]
    assert messages[0]["role"] == "system"
    assert "客服助手" in messages[0]["content"]


async def test_service_agent_stock_query_calls_check_stock():
    """含 SKU + 库存关键词 → 调 goods.check_stock"""
    llm = FakeLLM(responses=["SKU-A01 库存 100 件，现货充足"])
    agent = ServiceAgent(
        llm=llm,
        mcp=make_mock_dispatch(goods_client=MockGoodsClient()),
    )
    state = _state_with_user_msg("SKU-A01 还有没有货")
    result = await agent.run(state)
    assert "100 件" in result["messages"][0]["content"]


async def test_service_agent_sku_query_calls_get_goods():
    """仅含 SKU → 调 goods.get_goods"""
    llm = FakeLLM(responses=["这是无线蓝牙耳机，299 元"])
    agent = ServiceAgent(
        llm=llm,
        mcp=make_mock_dispatch(goods_client=MockGoodsClient()),
    )
    state = _state_with_user_msg("我想了解 SKU-A01")
    result = await agent.run(state)
    assert "299" in result["messages"][0]["content"]


async def test_service_agent_not_found_sku():
    """SKU 不存在 → 友好提示"""
    llm = FakeLLM()
    agent = ServiceAgent(
        llm=llm,
        mcp=make_mock_dispatch(goods_client=MockGoodsClient()),
    )
    state = _state_with_user_msg("SKU-XXX 有库存吗")
    result = await agent.run(state)
    assert "未找到" in result["messages"][0]["content"]
    assert len(llm.calls) == 0


async def test_service_agent_no_sku_pure_llm():
    """无 SKU 且无 mcp → 纯 LLM 对话，不调工具"""
    llm = FakeLLM(responses=["您好！有什么可以帮您"])
    agent = ServiceAgent(llm=llm)
    state = _state_with_user_msg("你好")
    result = await agent.run(state)
    assert result["messages"][0]["content"] == "您好！有什么可以帮您"


async def test_service_agent_no_sku_queries_rag():
    """无 SKU → 先查 RAG，有结果则基于知识库回答"""
    rag_result = json.dumps(
        [{"content": "七天无理由退货，签收7天内可退。", "source": "faq.md", "score": 0.85}],
        ensure_ascii=False,
    )

    async def _rag_handler(query):
        return rag_result

    mcp = MockMCPDispatchCenter({"rag.search_docs": _rag_handler})
    llm = FakeLLM(responses=["根据政策，七天无理由退货"])
    agent = ServiceAgent(llm=llm, mcp=mcp)
    state = _state_with_user_msg("怎么退货")
    result = await agent.run(state)

    # LLM 应收到含知识库内容的 extra_context（统一 RAG prompt 模板含"参考资料"）
    messages = llm.calls[0]
    system_msgs = [m for m in messages if m["role"] == "system"]
    assert any("参考资料" in m["content"] for m in system_msgs)
    assert result["messages"][0]["content"] == "根据政策，七天无理由退货"


async def test_service_agent_rag_uses_relaxed_prompt():
    """客服场景用宽松 RAG 模板：检索到无关片段也不强制'暂无相关档案'"""
    rag_result = json.dumps(
        [{"content": "七天无理由退货政策", "source": "faq.md", "score": 0.3}],
        ensure_ascii=False,
    )

    async def _rag_handler(query):
        return rag_result

    mcp = MockMCPDispatchCenter({"rag.search_docs": _rag_handler})
    llm = FakeLLM(responses=["这款商品的价格需要看具体型号，我可以帮您查一下"])
    agent = ServiceAgent(llm=llm, mcp=mcp)
    state = _state_with_user_msg("这个广告商品多少钱")
    result = await agent.run(state)

    messages = llm.calls[0]
    system_msgs = [m for m in messages if m["role"] == "system"]
    rag_sys = [m for m in system_msgs if "参考资料" in m["content"]]
    assert len(rag_sys) == 1
    # 宽松模式：不强制"请直接回复：暂无相关档案"
    assert "请直接回复" not in rag_sys[0]["content"]
    assert "常识" in rag_sys[0]["content"]


async def test_service_agent_rag_failure_falls_back_to_llm():
    """RAG 调用失败 → 降级纯 LLM 对话，不阻塞"""
    async def _rag_handler(query):
        raise RuntimeError("rag down")

    mcp = MockMCPDispatchCenter({"rag.search_docs": _rag_handler})
    llm = FakeLLM(responses=["抱歉，我无法回答"])
    agent = ServiceAgent(llm=llm, mcp=mcp)
    state = _state_with_user_msg("随便问问")
    result = await agent.run(state)
    # RAG 失败后仍走 LLM，无 extra_context（只有 system_prompt 一条 system）
    messages = llm.calls[0]
    system_msgs = [m for m in messages if m["role"] == "system"]
    assert len(system_msgs) == 1
    assert result["messages"][0]["content"] == "抱歉，我无法回答"


async def test_service_agent_rag_no_result_falls_back_to_llm():
    """RAG 无结果（未找到相关文档）→ 降级纯 LLM 对话"""
    async def _rag_handler(query):
        return "未找到相关文档"

    mcp = MockMCPDispatchCenter({"rag.search_docs": _rag_handler})
    llm = FakeLLM(responses=["我不太确定"])
    agent = ServiceAgent(llm=llm, mcp=mcp)
    state = _state_with_user_msg("冷门问题")
    result = await agent.run(state)
    messages = llm.calls[0]
    system_msgs = [m for m in messages if m["role"] == "system"]
    assert len(system_msgs) == 1  # 无 extra_context


# ========== 客服寒暄识别 ==========

async def test_service_agent_small_talk_skips_rag():
    """纯寒暄（LLM 标记 is_small_talk）→ 不查 RAG，直接 LLM 对话"""
    rag_calls = []

    async def _rag_handler(query):
        rag_calls.append(query)
        return json.dumps([{"content": "FAQ 片段", "source": "faq.md", "score": 0.5}])

    mcp = MockMCPDispatchCenter({"rag.search_docs": _rag_handler})
    llm = FakeLLM(responses=["你好呀！我是客服助手小E，有什么可以帮您？"])
    agent = ServiceAgent(llm=llm, mcp=mcp)
    state = _state_with_user_msg("你好")
    state["metadata"] = {"intent_extract": {"is_small_talk": True, "sku": None}}
    result = await agent.run(state)

    assert rag_calls == [], "寒暄不应触发 RAG 检索"
    assert result["messages"][0]["content"] == "你好呀！我是客服助手小E，有什么可以帮您？"


async def test_service_agent_business_msg_still_queries_rag():
    """带业务意图的消息（怎么退货）不判闲聊，仍走 RAG"""
    rag_calls = []

    async def _rag_handler(query):
        rag_calls.append(query)
        return json.dumps([{"content": "七天无理由退货", "source": "faq.md", "score": 0.9}])

    mcp = MockMCPDispatchCenter({"rag.search_docs": _rag_handler})
    llm = FakeLLM(responses=["根据政策可退货"])
    agent = ServiceAgent(llm=llm, mcp=mcp)
    state = _state_with_user_msg("怎么退货")
    result = await agent.run(state)

    assert len(rag_calls) == 1
    assert result["messages"][0]["content"] == "根据政策可退货"


# ========== OrderQueryAgent 测试（适配 mcp） ==========

from mcp_core.testing import make_mock_dispatch


async def test_order_query_no_order_id_prompts_user():
    llm = FakeLLM()
    agent = OrderQueryAgent(llm=llm, mcp=make_mock_dispatch(order_client=MockOrderClient()))
    state = _state_with_user_msg("查询订单")
    result = await agent.run(state)
    assert "订单号" in result["messages"][0]["content"]
    assert len(llm.calls) == 0


async def test_order_query_success_with_order_data():
    llm = FakeLLM(responses=["您的订单已支付"])
    agent = OrderQueryAgent(
        llm=llm,
        mcp=make_mock_dispatch(order_client=MockOrderClient()),
    )
    state = _state_with_user_msg("查询 ORD20240001")
    result = await agent.run(state)
    assert result["order_info"]["order_id"] == "ORD20240001"
    assert result["messages"][0]["content"] == "您的订单已支付"


async def test_order_query_not_found_returns_friendly_msg():
    llm = FakeLLM()
    agent = OrderQueryAgent(
        llm=llm,
        mcp=make_mock_dispatch(order_client=MockOrderClient()),
    )
    state = _state_with_user_msg("查询 ORD99999999")
    result = await agent.run(state)
    assert "未找到" in result["messages"][0]["content"]
    assert len(llm.calls) == 0


# ========== AftersaleAgent 测试（适配 mcp） ==========

def _make_webhook_client(handler) -> WebhookClient:
    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(transport=transport)
    return WebhookClient(client=client)


async def test_aftersale_no_order_id_prompts_user():
    """无订单号且 RAG 不可用 → 提示提供订单号"""
    llm = FakeLLM()
    agent = AftersaleAgent(llm=llm, mcp=make_mock_dispatch(order_client=MockOrderClient()))
    state = _state_with_user_msg("我要退货")
    result = await agent.run(state)
    assert "订单号" in result["messages"][0]["content"]


async def test_aftersale_no_order_id_queries_rag():
    """无订单号 → 先查 RAG 退换货政策，有结果则基于知识库回答"""
    rag_result = json.dumps(
        [{"content": "七天无理由退货，签收7天内可退。", "source": "return_policy.md", "score": 0.88}],
        ensure_ascii=False,
    )

    async def _rag_handler(query):
        return rag_result

    mcp = MockMCPDispatchCenter({"rag.search_docs": _rag_handler})
    llm = FakeLLM(responses=["根据退换货政策，七天无理由退货"])
    agent = AftersaleAgent(llm=llm, mcp=mcp)
    state = _state_with_user_msg("退货政策是什么")
    result = await agent.run(state)

    messages = llm.calls[0]
    system_msgs = [m for m in messages if m["role"] == "system"]
    assert any("参考资料" in m["content"] for m in system_msgs)
    assert result["messages"][0]["content"] == "根据退换货政策，七天无理由退货"


async def test_aftersale_rag_no_result_prompts_order_id():
    """无订单号且 RAG 无结果 → 提示提供订单号创建工单"""
    async def _rag_handler(query):
        return "未找到相关文档"

    mcp = MockMCPDispatchCenter({"rag.search_docs": _rag_handler})
    llm = FakeLLM()
    agent = AftersaleAgent(llm=llm, mcp=mcp)
    state = _state_with_user_msg("随便问问")
    result = await agent.run(state)
    assert "订单号" in result["messages"][0]["content"]
    assert len(llm.calls) == 0  # 未走 LLM


async def test_aftersale_order_not_found():
    llm = FakeLLM()
    agent = AftersaleAgent(
        llm=llm,
        mcp=make_mock_dispatch(order_client=MockOrderClient()),
    )
    state = _state_with_user_msg("ORD99999999 退货")
    result = await agent.run(state)
    assert "未找到" in result["messages"][0]["content"]


async def test_aftersale_triggers_feishu_approval(monkeypatch):
    """售后：后端直连飞书审批 API 发起审批（方案 B）"""
    from config.settings import settings as _settings
    from feishu_sdk import approval as _approval

    monkeypatch.setattr(_settings, "FEISHU_APPROVAL_CODE", "approval_code_test")
    created = {}

    async def _fake_create(**kwargs):
        created.update(kwargs)
        return "appr_test_001"

    monkeypatch.setattr(_approval, "create_approval_instance", _fake_create)

    hil = HumanInLoop()
    llm = FakeLLM()
    agent = AftersaleAgent(
        llm=llm,
        mcp=make_mock_dispatch(order_client=MockOrderClient()),
        hil=hil,
    )
    state = _state_with_user_msg("ORD20240001 要退货")
    state["session_id"] = "sess_test"
    state["user_id"] = "ou_after"
    result = await agent.run(state)

    assert result["aftersale_ticket"]["status"] == "pending_approval"
    assert result["aftersale_ticket"]["instance_code"] == "appr_test_001"
    assert result["handoff_to_human"] is True
    assert "审批编号" in result["messages"][0]["content"]
    # 审批参数正确传递
    assert created["approval_code"] == "approval_code_test"
    assert created["user_id"] == "ou_after"
    assert created["order_id"] == "ORD20240001"
    # intervention 已关联 instance_code（审批事件回流反查用）
    req = hil.find_by_context("feishu_instance_code", "appr_test_001")
    assert req is not None
    assert req.context["order_id"] == "ORD20240001"


async def test_aftersale_approval_unavailable_degrades(monkeypatch):
    """售后：审批未配置/失败 → 降级手动处理"""
    from config.settings import settings as _settings
    from feishu_sdk import approval as _approval

    async def _fake_create(**kwargs):
        raise RuntimeError("approval api down")

    monkeypatch.setattr(_approval, "create_approval_instance", _fake_create)
    monkeypatch.setattr(_settings, "FEISHU_APPROVAL_CODE", "approval_code_test")

    llm = FakeLLM()
    agent = AftersaleAgent(
        llm=llm,
        mcp=make_mock_dispatch(order_client=MockOrderClient()),
    )
    state = _state_with_user_msg("ORD20240001 退款")
    state["session_id"] = "sess_test"
    state["user_id"] = "ou_after"
    result = await agent.run(state)
    assert result["aftersale_ticket"]["status"] == "pending_manual"
    assert "暂不可用" in result["messages"][0]["content"]


# ========== RiskControlAgent 测试（适配 mcp） ==========

async def test_risk_control_no_order_id_prompts_user():
    llm = FakeLLM()
    agent = RiskControlAgent(llm=llm, mcp=make_mock_dispatch(order_client=MockOrderClient()))
    state = _state_with_user_msg("检查风控")
    result = await agent.run(state)
    assert "订单号" in result["messages"][0]["content"]


async def test_risk_control_large_order_triggers_intervention():
    llm = FakeLLM()
    hil = HumanInLoop()
    agent = RiskControlAgent(
        llm=llm,
        mcp=make_mock_dispatch(order_client=MockOrderClient()),
        hil=hil,
    )
    state = _state_with_user_msg("ORD20240002 风控检查")
    state["session_id"] = "sess_risk"
    result = await agent.run(state)
    assert result["risk_flag"] is True
    assert result["handoff_to_human"] is True
    assert "大额" in result["handoff_reason"]
    pending = hil.list_pending("sess_risk")
    assert len(pending) == 1
    assert pending[0].status == PENDING
    assert "1299" in pending[0].reason


async def test_risk_control_triggers_feishu_approval(monkeypatch):
    """风控大额订单：复用飞书审批（方案 B），intervention 关联 instance_code"""
    from config.settings import settings as _settings
    from feishu_sdk import approval as _approval

    monkeypatch.setattr(_settings, "FEISHU_APPROVAL_CODE", "approval_code_test")
    created = {}

    async def _fake_create(**kwargs):
        created.update(kwargs)
        return "appr_risk_001"

    monkeypatch.setattr(_approval, "create_approval_instance", _fake_create)

    hil = HumanInLoop()
    llm = FakeLLM()
    agent = RiskControlAgent(
        llm=llm,
        mcp=make_mock_dispatch(order_client=MockOrderClient()),
        hil=hil,
    )
    state = _state_with_user_msg("ORD20240002 风控检查")
    state["session_id"] = "sess_risk2"
    state["user_id"] = "ou_risk"
    result = await agent.run(state)

    assert result["risk_flag"] is True
    assert "已发起审批" in result["messages"][0]["content"]
    assert created["order_id"] == "ORD20240002"
    # intervention 已关联 instance_code（回流反查用）
    req = hil.find_by_context("feishu_instance_code", "appr_risk_001")
    assert req is not None


async def test_risk_control_small_order_passes():
    llm = FakeLLM()
    hil = HumanInLoop()
    agent = RiskControlAgent(
        llm=llm,
        mcp=make_mock_dispatch(order_client=MockOrderClient()),
        hil=hil,
    )
    state = _state_with_user_msg("ORD20240001 风控检查")
    result = await agent.run(state)
    assert result["risk_flag"] is False
    assert "通过" in result["messages"][0]["content"]
    assert len(hil.list_pending()) == 0


async def test_risk_control_custom_threshold():
    llm = FakeLLM()
    hil = HumanInLoop()
    agent = RiskControlAgent(
        llm=llm,
        mcp=make_mock_dispatch(order_client=MockOrderClient()),
        hil=hil,
        threshold=200.0,
    )
    state = _state_with_user_msg("ORD20240001 风控检查")
    state["session_id"] = "sess_risk2"
    result = await agent.run(state)
    assert result["risk_flag"] is True


async def test_risk_control_order_not_found():
    llm = FakeLLM()
    agent = RiskControlAgent(llm=llm, mcp=make_mock_dispatch(order_client=MockOrderClient()))
    state = _state_with_user_msg("ORD99999999 风控")
    result = await agent.run(state)
    assert "未找到" in result["messages"][0]["content"]


# ========== 端到端图谱测试 ==========

def test_route_by_intent_valid():
    state = default_state(user_id="u", session_id="s")
    state["intent"] = "service"
    assert route_by_intent(state) == "service"
    state["intent"] = "order_query"
    assert route_by_intent(state) == "order_query"


def test_route_by_intent_invalid_falls_back():
    state = default_state(user_id="u", session_id="s")
    state["intent"] = "unknown"
    assert route_by_intent(state) == "service"


def test_route_by_intent_none_falls_back():
    state = default_state(user_id="u", session_id="s")
    assert route_by_intent(state) == "service"


async def test_end_node_returns_goodbye():
    state = default_state(user_id="u", session_id="s")
    result = await end_node(state)
    assert result["messages"][0]["role"] == "assistant"
    assert "再见" in result["messages"][0]["content"]


async def test_graph_end_to_end_service_flow():
    """端到端：客服流程（LLM 路由 → service）"""
    llm = FakeLLM(responses=[_intent_json(intent="service"), "您好，推荐耳机"])
    graph = await build_graph(llm=llm, mcp=make_mock_dispatch(order_client=MockOrderClient()))

    state = default_state(user_id="U_E2E", session_id="sess_e2e")
    state["messages"] = [{"role": "user", "content": "你好，推荐商品"}]

    result = await graph.ainvoke(state)

    assert result["intent"] == "service"
    assert result["routed_agent"] == "service"
    # 最后一条消息是 assistant 回复
    last_msg = _normalize_msg(result["messages"][-1])
    assert last_msg["role"] == "assistant"
    assert "推荐耳机" in last_msg["content"]


async def test_graph_end_to_end_order_query_flow():
    """端到端：订单查询流程（LLM 路由 → order_query + 提取订单号）"""
    llm = FakeLLM(responses=[
        _intent_json(intent="order_query", order_id="ORD20240001"),
        "您的订单已支付，金额 299 元",
    ])
    graph = await build_graph(llm=llm, mcp=make_mock_dispatch(order_client=MockOrderClient()))

    state = default_state(user_id="U_E2E", session_id="sess_e2e2")
    state["messages"] = [{"role": "user", "content": "查询订单 ORD20240001"}]

    result = await graph.ainvoke(state)

    assert result["intent"] == "order_query"
    assert result["order_info"]["order_id"] == "ORD20240001"
    last_msg = _normalize_msg(result["messages"][-1])
    assert last_msg["role"] == "assistant"


async def test_graph_end_to_end_end_flow():
    """端到端：结束流程（LLM 路由 → end）"""
    llm = FakeLLM(responses=[_intent_json(intent="end")])
    graph = await build_graph(llm=llm, mcp=make_mock_dispatch(order_client=MockOrderClient()))

    state = default_state(user_id="U_E2E", session_id="sess_e2e3")
    state["messages"] = [{"role": "user", "content": "再见"}]

    result = await graph.ainvoke(state)

    assert result["intent"] == "end"
    last_msg = _normalize_msg(result["messages"][-1])
    assert "再见" in last_msg["content"]


async def test_graph_end_to_end_risk_control_flow():
    """端到端：风控流程（LLM 路由 → risk_control，大额订单触发人工介入）"""
    from core.human_in_loop import default_hil
    # 清空 default_hil 避免受其他测试影响
    default_hil._pending.clear()
    default_hil._by_thread.clear()

    llm = FakeLLM(responses=[_intent_json(intent="risk_control")])
    graph = await build_graph(llm=llm, mcp=make_mock_dispatch(order_client=MockOrderClient()))

    state = default_state(user_id="U_E2E", session_id="sess_e2e4")
    state["messages"] = [{"role": "user", "content": "ORD20240002 风控检查"}]

    result = await graph.ainvoke(state)

    assert result["intent"] == "risk_control"
    assert result["risk_flag"] is True
    assert result["handoff_to_human"] is True


"""图端到端流程测试

验证 build_graph 构建的完整对话链路：
    用户消息 → router → (service|order_query|aftersale|risk_control|end) → END

使用 FakeLLM + MockMCPDispatchCenter 注入，避免真实网络与子进程。
"""
from __future__ import annotations

from typing import Optional

from agents.base_agent import _normalize_msg
from core.graph_registry import build_graph
from core.state_schema import EcomState, default_state
from llm_adapter.llm_base import LLMBase
from mcp_core.testing import make_mock_dispatch
from tools.mock.mock_order import MockOrderClient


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


def _mock_mcp():
    """构造注入 MockOrderClient 的 MCP 调度中心 mock"""
    return make_mock_dispatch(order_client=MockOrderClient())


# ========== 端到端图谱流程测试 ==========

async def test_graph_end_to_end_service_flow():
    """端到端：客服流程（router 规则命中 service → service 走 LLM）"""
    llm = FakeLLM(responses=["您好，推荐耳机"])
    graph = await build_graph(llm=llm, mcp=_mock_mcp())
    state = default_state(user_id="U_E2E", session_id="sess_e2e")
    state["messages"] = [{"role": "user", "content": "你好，推荐商品"}]
    result = await graph.ainvoke(state)
    assert result["intent"] == "service"
    assert result["routed_agent"] == "service"
    last_msg = _normalize_msg(result["messages"][-1])
    assert last_msg["role"] == "assistant"
    assert "推荐耳机" in last_msg["content"]


async def test_graph_end_to_end_order_query_flow():
    """端到端：订单查询流程（规则命中 order_query，通过 MCP 调 order.get_order）"""
    llm = FakeLLM(responses=["您的订单已支付，金额 299 元"])
    graph = await build_graph(llm=llm, mcp=_mock_mcp())
    state = default_state(user_id="U_E2E", session_id="sess_e2e2")
    state["messages"] = [{"role": "user", "content": "查询订单 ORD20240001"}]
    result = await graph.ainvoke(state)
    assert result["intent"] == "order_query"
    assert result["order_info"]["order_id"] == "ORD20240001"
    last_msg = _normalize_msg(result["messages"][-1])
    assert last_msg["role"] == "assistant"


async def test_graph_end_to_end_end_flow():
    """端到端：结束流程（规则命中 end）"""
    llm = FakeLLM()
    graph = await build_graph(llm=llm, mcp=_mock_mcp())
    state = default_state(user_id="U_E2E", session_id="sess_e2e3")
    state["messages"] = [{"role": "user", "content": "再见"}]
    result = await graph.ainvoke(state)
    assert result["intent"] == "end"
    last_msg = _normalize_msg(result["messages"][-1])
    assert "再见" in last_msg["content"]


async def test_graph_end_to_end_risk_control_flow():
    """端到端：风控流程（规则命中 risk_control，大额订单触发人工介入）"""
    from core.human_in_loop import default_hil
    # 清空 default_hil 避免受其他测试影响
    default_hil._pending.clear()
    default_hil._by_thread.clear()

    llm = FakeLLM()
    graph = await build_graph(llm=llm, mcp=_mock_mcp())
    state = default_state(user_id="U_E2E", session_id="sess_e2e4")
    state["messages"] = [{"role": "user", "content": "ORD20240002 风控检查"}]
    result = await graph.ainvoke(state)
    assert result["intent"] == "risk_control"
    assert result["risk_flag"] is True
    assert result["handoff_to_human"] is True


# ========== MCP 生命周期测试 ==========
import pytest


@pytest.mark.e2e
async def test_shutdown_stops_dispatch():
    """shutdown 应关闭 MCP 调度中心并清空全局单例"""
    from core import graph_registry as gr
    await gr.get_default_graph()
    assert gr._dispatch is not None
    await gr.shutdown()
    assert gr._dispatch is None


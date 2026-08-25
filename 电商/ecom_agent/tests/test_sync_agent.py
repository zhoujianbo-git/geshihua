import pytest
from datetime import datetime
from agents.同步Agent.sync_agent import SyncAgent
from business.sync_data.db import init_db
from business.sync_data.db import get_db_session
from business.sync_data.models import SyncOrder


class FakeLLM:
    """可预设回复的 LLM mock，匹配 BaseAgent 调用的 chat(messages) -> str 接口"""

    def __init__(self, responses=None):
        self.responses = list(responses) if responses else []
        self.calls = []

    async def chat(self, messages, **kwargs):
        self.calls.append(messages)
        return self.responses.pop(0) if self.responses else "mock reply"


@pytest.fixture(autouse=True)
def _init_db(tmp_path):
    init_db(str(tmp_path / "test.db"))


async def test_sync_agent_trigger_no_diff():
    """触发对账：sync_action=trigger 且 MCP 未配置 → 友好提示「同步功能未启用」"""
    llm = FakeLLM()
    agent = SyncAgent(llm=llm)  # mcp=None
    state = {
        "messages": [{"role": "user", "content": "跑一下昨天对账"}],
        "session_id": "s1",
        "metadata": {"intent_extract": {"sync_action": "trigger", "target_day": None}},
    }
    result = await agent.run(state)
    assert "同步功能未启用" in result["messages"][0]["content"]


async def test_sync_agent_query_no_data():
    """查询无数据 → 提示触发同步（sync_action 缺失时兜底 query）"""
    llm = FakeLLM()
    agent = SyncAgent(llm=llm)
    state = {"messages": [{"role": "user", "content": "昨天销售额多少"}], "session_id": "s1"}
    result = await agent.run(state)
    assert "暂无数据" in result["messages"][0]["content"]


async def test_sync_agent_data_sync_word_goes_query():
    """sync_action=query（如"数据同步了什么"）→ 查数据而非触发对账"""
    llm = FakeLLM()
    agent = SyncAgent(llm=llm)  # mcp=None：若误走 trigger 会返回"同步功能未启用"
    state = {
        "messages": [{"role": "user", "content": "数据同步了什么"}],
        "session_id": "s1",
        "metadata": {"intent_extract": {"sync_action": "query", "target_day": None}},
    }
    result = await agent.run(state)
    assert "暂无数据" in result["messages"][0]["content"], "应走 query 而非 trigger"


# --- _resolve_action 承接推断测试 ---

async def test_resolve_action_uses_explicit_llm_action():
    """优先级 1：LLM 显式 sync_action 优先"""
    llm = FakeLLM()
    agent = SyncAgent(llm=llm)
    state = {
        "messages": [{"role": "user", "content": "跑一下对账"}],
        "session_id": "s1",
        "metadata": {
            "intent_extract": {"sync_action": "trigger"},  # 显式 trigger
            "last_sync_action": "query",  # 即使上轮有 action
        },
    }
    result = await agent.run(state)
    # mcp=None → trigger 走"同步功能未启用"
    assert "同步功能未启用" in result["messages"][0]["content"]


async def test_resolve_action_fallback_to_query():
    """优先级 3：无 LLM action + 无 last_action + 无关键词 → 兜底 query"""
    llm = FakeLLM()
    agent = SyncAgent(llm=llm)
    state = {
        "messages": [{"role": "user", "content": "你好"}],
        "session_id": "s1",
        "metadata": {"intent_extract": {}},  # 无 sync_action
    }
    result = await agent.run(state)
    assert "暂无数据" in result["messages"][0]["content"]  # query 路径


async def test_resolve_action_followup_after_query_to_query():
    """承接推断：上轮 query + 本轮含"昨天" → 继续 query"""
    llm = FakeLLM()
    agent = SyncAgent(llm=llm)
    state = {
        "messages": [{"role": "user", "content": "那昨天的呢"}],
        "session_id": "s1",
        "metadata": {
            "intent_extract": {},
            "last_sync_action": "query",
        },
    }
    result = await agent.run(state)
    assert "暂无数据" in result["messages"][0]["content"]


async def test_handle_trigger_records_last_sync_action():
    """_handle_trigger 末尾写入 metadata.last_sync_action=trigger"""
    llm = FakeLLM()
    agent = SyncAgent(llm=llm)  # mcp=None
    state = {
        "messages": [{"role": "user", "content": "跑一下对账"}],
        "session_id": "s1",
        "metadata": {"intent_extract": {"sync_action": "trigger"}},
    }
    result = await agent.run(state)
    assert result["metadata"]["last_sync_action"] == "trigger"


async def test_handle_query_records_last_sync_action():
    """_handle_query 末尾写入 metadata.last_sync_action=query"""
    llm = FakeLLM()
    agent = SyncAgent(llm=llm)
    state = {
        "messages": [{"role": "user", "content": "昨天销售额"}],
        "session_id": "s1",
        "metadata": {"intent_extract": {"sync_action": "query"}},
    }
    result = await agent.run(state)
    assert result["metadata"]["last_sync_action"] == "query"


async def test_sync_agent_top_sales_provides_sorted_order_details():
    """查询“销售额最高的前五条”时，把按金额倒序的订单明细传给 LLM"""
    session = get_db_session()
    session.add_all([
        SyncOrder(
            platform="amazon", platform_order_id="ORD-LOW", sku="SKU-LOW",
            qty=1, amount=50.0, currency="USD",
            order_time=datetime(2026, 8, 15, 11, 30),
        ),
        SyncOrder(
            platform="tiktok", platform_order_id="ORD-HIGH", sku="SKU-TOP",
            qty=2, amount=100.0, currency="USD",
            order_time=datetime(2026, 8, 15, 10, 0),
        ),
    ])
    session.commit()
    session.close()

    llm = FakeLLM()
    agent = SyncAgent(llm=llm)
    state = {
        "messages": [{
            "role": "user",
            "content": "昨天的账单数据中销售额最高的前五条分别是什么",
        }],
        "session_id": "s1",
        "metadata": {
            "intent_extract": {"sync_action": "query", "target_day": "2026-08-15"},
        },
    }

    await agent.run(state)

    context_message = llm.calls[-1][1]["content"]
    assert "最高销售额明细（前5条）" in context_message
    assert context_message.index("ORD-HIGH") < context_message.index("ORD-LOW")
    assert '"sku": "SKU-TOP"' in context_message

"""LLM 意图识别器测试

覆盖：JSON 解析容错、字段校验、确定性兜底、LLM 失败降级。
"""
import json
from unittest.mock import AsyncMock

import pytest

from core.intent_detector import (
    IntentResult,
    _parse_json_reply,
    _normalize_intent,
    detect_intent,
    fallback_intent,
)


class FakeLLM:
    """简单 LLM mock：返回预设回复"""

    def __init__(self, replies=None):
        self.replies = list(replies) if replies else []
        self.calls = 0

    async def chat(self, messages, **kwargs):
        self.calls += 1
        return self.replies.pop(0) if self.replies else "{}"


def _j(**kw):
    d = {
        "intent": "service", "is_followup": False, "is_small_talk": False,
        "order_id": None, "sku": None, "target_day": None,
        "sync_action": None, "reason": "",
    }
    d.update(kw)
    return json.dumps(d, ensure_ascii=False)


# ── JSON 解析容错 ──

def test_parse_plain_json():
    assert _parse_json_reply('{"intent": "sync"}')["intent"] == "sync"


def test_parse_with_fence():
    assert _parse_json_reply('```json\n{"intent": "service"}\n```')["intent"] == "service"


def test_parse_with_prefix_suffix():
    assert _parse_json_reply('好的，结果是 {"intent": "aftersale"} 完毕')["intent"] == "aftersale"


def test_parse_garbage_returns_none():
    assert _parse_json_reply("乱七八糟") is None
    assert _parse_json_reply("") is None


def test_normalize_intent():
    assert _normalize_intent("sync") == "sync"
    assert _normalize_intent("ORDER_QUERY") == "order_query"
    assert _normalize_intent("意图是 aftersale") == "aftersale"
    assert _normalize_intent("") == "service"
    assert _normalize_intent("未知") == "service"


# ── 确定性兜底 ──

def test_fallback_entity_order():
    r = fallback_intent("ORD20240001 到哪了")
    assert r.intent == "order_query"
    assert r.order_id == "ORD20240001"


def test_fallback_entity_sku():
    r = fallback_intent("SKU-A01 有货吗")
    assert r.intent == "service"
    assert r.sku == "SKU-A01"


def test_fallback_default_service():
    assert fallback_intent("你好").intent == "service"
    assert fallback_intent("").intent == "service"
    assert fallback_intent(None).intent == "service"


# ── detect_intent 主流程 ──

@pytest.mark.asyncio
async def test_detect_intent_full_fields():
    llm = FakeLLM([_j(intent="sync", sync_action="trigger", target_day="2026-08-07",
                      is_followup=False, reason="用户要求跑对账")])
    r = await detect_intent(llm, "跑一下昨天对账", [])
    assert r.intent == "sync"
    assert r.sync_action == "trigger"
    assert r.target_day == "2026-08-07"
    assert r.raw


@pytest.mark.asyncio
async def test_detect_intent_passes_history():
    llm = FakeLLM([_j(intent="order_query", is_followup=True, order_id="ORD20240001")])
    history = [{"role": "user", "content": "帮我查订单"}, {"role": "assistant", "content": "请提供订单号"}]
    r = await detect_intent(llm, "ORD20240001", history)
    assert r.intent == "order_query"
    assert r.is_followup is True
    assert r.order_id == "ORD20240001"


@pytest.mark.asyncio
async def test_detect_intent_invalid_sync_action_ignored():
    """sync 但 sync_action 非法 → 置 None"""
    llm = FakeLLM([_j(intent="sync", sync_action="delete_all")])
    r = await detect_intent(llm, "对账", [])
    assert r.sync_action == "query"


@pytest.mark.asyncio
async def test_detect_intent_bad_order_id_ignored():
    """order_id 格式非法 → None"""
    llm = FakeLLM([_j(intent="order_query", order_id="不是订单号")])
    r = await detect_intent(llm, "查订单", [])
    assert r.order_id is None


@pytest.mark.asyncio
async def test_detect_intent_llm_failure_falls_back():
    async def _boom(messages, **kw):
        raise RuntimeError("down")

    llm = FakeLLM()
    llm.chat = _boom
    r = await detect_intent(llm, "ORD20240001", [])
    assert r.intent == "order_query"
    assert r.order_id == "ORD20240001"


@pytest.mark.asyncio
async def test_detect_intent_garbage_falls_back():
    llm = FakeLLM(["不是 json"])
    r = await detect_intent(llm, "随便聊聊", [])
    assert r.intent == "service"


# ── 强信号词护栏 ──

@pytest.mark.asyncio
async def test_guard_corrects_misjudged_sync():
    """LLM 误判 service + 消息含"对账" → 护栏修正为 sync"""
    llm = FakeLLM([_j(intent="service", reason="误判")])
    r = await detect_intent(llm, "跑一下昨天对账", [])
    assert r.intent == "sync"
    assert "护栏" in r.reason


@pytest.mark.asyncio
async def test_guard_does_not_overwrite_correct_service():
    """"这个广告商品多少钱"不含强 sync 词 → 保持 service，不误伤"""
    llm = FakeLLM([_j(intent="service")])
    r = await detect_intent(llm, "这个广告商品多少钱", [])
    assert r.intent == "service"


@pytest.mark.asyncio
async def test_guard_applies_on_fallback():
    """LLM 输出不可解析（走兜底）时护栏仍生效：含"对账"→ sync"""
    llm = FakeLLM(["不是 json"])
    r = await detect_intent(llm, "跑一下昨天对账", [])
    assert r.intent == "sync"


def test_parse_truncated_json():
    """LLM 输出被截断（缺右括号）也能容错解析"""
    truncated = '{"intent": "sync", "sync_action": "trigger", "reason": "用户要'
    data = _parse_json_reply(truncated)
    assert data is not None
    assert data["intent"] == "sync"


@pytest.mark.asyncio
async def test_guard_fixes_sync_action_on_empty():
    """LLM 输出空（intent 兜底+护栏修正）时 sync_action 也按动词修正为 trigger"""
    llm = FakeLLM([""])  # 空输出 → 兜底 → 护栏
    r = await detect_intent(llm, "跑一下昨天对账", [])
    assert r.intent == "sync"
    assert r.sync_action == "trigger"


# ── 回归：2026-08-10 "同步7号数据"误判 query 的 bug ──

@pytest.mark.asyncio
async def test_guard_sync_word_alone_triggers():
    """'同步7号数据'含'同步'(不含'同步一下')→sync_action 修正为 trigger

    回归 2026-08-10 bug：护栏词仅含'同步一下'，'同步7号数据'漏判为 query，
    导致用户触发同步却被当查询返回'暂无数据'。
    """
    llm = FakeLLM([""])  # 空输出 → 兜底 → 护栏
    r = await detect_intent(llm, "同步7号数据", [])
    assert r.intent == "sync"
    assert r.sync_action == "trigger"


@pytest.mark.asyncio
async def test_detect_intent_injects_today_date():
    """detect_intent 应在 user_content 注入今天日期，供 LLM 解析'7号'等相对日期

    回归 2026-08-10 bug：prompt 无今天日期，LLM 无法把'7号'解析成 YYYY-MM-DD，
    输出被截断成 '202' 导致 target_day 解析失败回退昨天。
    """
    from datetime import date
    mock = AsyncMock()
    mock.chat.return_value = _j(intent="sync", sync_action="query")
    await detect_intent(mock, "同步7号数据", [])
    sent_messages = mock.chat.call_args.args[0]
    today_str = date.today().isoformat()
    assert today_str in sent_messages[-1]["content"], (
        f"user_content 应含今天日期 {today_str}，否则 LLM 无法解析相对日期"
    )

"""路由 Agent：意图识别与分流

意图识别由 LLM 结构化输出完成（core.intent_detector），
替代早期硬编码关键词表，仅保留确定性兜底（纯实体/空消息）。
识别结果写入 state.intent / state.routed_agent，并把提取的实体
（订单号/SKU/日期/sync_action/寒暄标记）写入 metadata.intent_extract，
供下游业务 Agent 复用，避免各自重复解析。

承接快路（多轮优化）：
    用户连续发消息追问上一轮领域时（如"那 SKU002 呢"、"好了吗"），
    直接保留上一轮 intent 跳过 LLM 调用，避免误判 + 节省 token。
"""
from __future__ import annotations

import re
from typing import Any, Optional

from agents.base_agent import BaseAgent, _normalize_msg
from core.exceptions import RouterError
from core.intent_detector import detect_intent
from core.state_schema import EcomState


# 支持的意图标签（与 graph_registry 中节点名一致）
INTENTS = ("service", "order_query", "aftersale", "risk_control", "sync", "end")

# 可承接的意图（其他意图不承接，直接走全意图识别）
_FOLLOWUP_INTENTS = {"sync", "aftersale", "risk_control", "order_query"}

# 承接触发词：短消息含任一即视为承接
# 注意：避免单字"再"等易误判词（"再见"含"再"会被误判为承接）
_FOLLOWUP_WORDS = {
    "那个", "这个", "它", "具体", "继续", "然后", "接着",
    "详情", "为什么", "怎么会", "哪个", "哪些", "怎么样", "呢",
    "处理", "建议", "推了吗", "好了吗", "结果", "咋", "咋办",
    "怎么办", "如何", "可以吗", "对吗", "是吗", "不是吗",
    "再说", "再看", "再问", "再来", "再帮",
}

# 话题切换信号词：含任一即强制走全意图识别
_TOPIC_SWITCH_WORDS = {
    "换我问", "换个话题", "另外", "对了", "顺便问",
    "我想问", "帮我查一下", "我想了解",
}

# 结束信号词：含任一即不承接，走 LLM 全意图识别（让 LLM 识别为 end）
_END_SIGNAL_WORDS = {
    "再见", "拜拜", "结束", "退下", "bye", "goodbye", "告辞", "走了",
}

# 关键词抽取正则（用于承接判定：用户消息是否引用上轮回复里的实体）
_SKU_RE = re.compile(r"SKU[-]?[A-Z0-9]+", re.IGNORECASE)
_ORDER_RE = re.compile(r"ORD\d{6,}", re.IGNORECASE)
_PLATFORM_RE = re.compile(r"amazon|tiktok|erp|google_ads|google ads", re.IGNORECASE)


def _extract_keywords(text: str) -> list[str]:
    """从文本中抽取关键词（SKU/订单号/平台名）用于承接判定"""
    if not text:
        return []
    kws: list[str] = []
    for m in _SKU_RE.findall(text):
        kws.append(m.upper())
    for m in _ORDER_RE.findall(text):
        kws.append(m.upper())
    for m in _PLATFORM_RE.findall(text):
        kws.append(m.lower())
    return kws


class RouterAgent(BaseAgent):
    """意图路由 Agent

    流程：
        1. 空消息 → service
        2. 承接快路：上一轮是可承接意图 + 本轮是承接消息 → 保留 intent 跳过 LLM
        3. LLM 结构化识别意图 + 提取实体（含承接语/寒暄判断）
        4. 结果写入 state 与 metadata.intent_extract
    """

    name = "router"

    @property
    def system_prompt(self) -> str:
        # 路由本身不产生面向用户的回复，system_prompt 仅作占位（BaseAgent 抽象要求）
        return "你是电商客服路由助手。"

    async def run(self, state: EcomState) -> dict[str, Any]:
        user_msg = self._last_user_message(state)

        # 空消息兜底
        if not user_msg:
            return {"intent": "service", "routed_agent": "service"}

        metadata = dict(state.get("metadata") or {})

        # 承接快路：上一轮是可承接意图 + 本轮是承接消息 → 跳过 LLM
        last_agent = metadata.get("last_routed_agent")
        if last_agent in _FOLLOWUP_INTENTS and self._is_followup(user_msg, state):
            # 保留 intent_extract 的实体（order_id/sku）供下游复用，
            # 但清除 sync_action（上轮的 action 不应被 _resolve_action 当本轮用）
            extract = metadata.get("intent_extract") or {}
            extract.pop("sync_action", None)
            if extract:
                metadata["intent_extract"] = extract
            else:
                metadata.pop("intent_extract", None)
            return {
                "intent": last_agent,
                "routed_agent": last_agent,
                "metadata": metadata,
            }

        # LLM 意图识别（内部已含失败兜底）
        result = await detect_intent(
            self.llm,
            user_msg,
            self._history_messages(state),
        )
        intent = result.intent

        # 记录上一轮领域（结束会话时清除），供 LLM 承接判断冗余兜底
        if intent == "end":
            metadata.pop("last_routed_agent", None)
        else:
            metadata["last_routed_agent"] = intent

        # 提取字段写入 metadata，供下游 Agent 复用（避免各自正则/关键词重复解析）
        metadata["intent_extract"] = {
            "order_id": result.order_id,
            "sku": result.sku,
            "target_day": result.target_day,
            "sync_action": result.sync_action,
            "is_small_talk": result.is_small_talk,
        }

        return {"intent": intent, "routed_agent": intent, "metadata": metadata}

    def _is_followup(self, user_msg: str, state: EcomState) -> bool:
        """承接判定（纯规则，不调 LLM，毫秒级）

        判定逻辑：
        1. 含话题切换词 → False（强制走全意图识别）
        2. 短消息（<30 字）+ 含承接词 → True
        3. 引用上一轮 assistant 回复里的关键词（SKU/订单号/平台）→ True
        """
        if not user_msg:
            return False

        # 1. 结束信号 → 不承接（走 LLM 识别为 end）
        if any(w in user_msg.lower() for w in _END_SIGNAL_WORDS):
            return False

        # 2. 话题切换 → 不承接
        if any(w in user_msg for w in _TOPIC_SWITCH_WORDS):
            return False

        # 3. 短消息 + 承接词
        if len(user_msg) < 30 and any(w in user_msg for w in _FOLLOWUP_WORDS):
            return True

        # 4. 引用上轮 assistant 回复里的关键词
        history = state.get("messages") or []
        for m in reversed(history):
            d = _normalize_msg(m)
            if d["role"] == "assistant" and d["content"]:
                for kw in _extract_keywords(d["content"]):
                    if kw.lower() in user_msg.lower():
                        return True
                break  # 只看最近一条 assistant

        return False

    def _normalize_intent(self, reply: str) -> str:
        """从 LLM 回复中提取合法标签（容错，兼容旧测试）"""
        if not reply:
            return "service"
        reply_lower = reply.strip().lower()
        for valid in INTENTS:
            if valid in reply_lower:
                return valid
        return "service"

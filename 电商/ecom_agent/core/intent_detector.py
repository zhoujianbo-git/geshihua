"""LLM 意图识别器（替代硬编码关键词路由）

把"语义判断"全部交给 LLM 结构化输出，仅保留极少量确定性兜底：
    - 空消息 → service
    - LLM 失败 / 输出不可解析 → 纯实体正则兜底（ORD 订单号→order_query，SKU→service）
    - 其余意图、寒暄、承接语、实体提取、sync 细分动作全部由 LLM 判断

输出字段（IntentResult）：
    intent        service/order_query/aftersale/risk_control/sync/end
    is_followup   是否承接上文（订单号/SKU/代指短句且上文有明确领域）
    is_small_talk 是否纯寒暄
    order_id      订单号（ORD 开头）
    sku           商品 SKU
    target_day    目标日期（ISO，sync 用）
    sync_action   sync 细分：trigger/query
    reason        判断依据
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Optional

from config.log_config import get_logger

logger = get_logger("core.intent")

VALID_INTENTS = ("service", "order_query", "aftersale", "risk_control", "sync", "end")
VALID_SYNC_ACTIONS = ("trigger", "query")

# 确定性兜底正则（仅用于 LLM 不可用时的最小回退）
_ORDER_RE = re.compile(r"ORD\d+", re.IGNORECASE)
_SKU_RE = re.compile(r"SKU[-]?[A-Z0-9]+", re.IGNORECASE)


@dataclass
class IntentResult:
    """LLM 意图识别结果"""

    intent: str = "service"
    is_followup: bool = False
    is_small_talk: bool = False
    order_id: Optional[str] = None
    sku: Optional[str] = None
    target_day: Optional[str] = None
    sync_action: Optional[str] = None
    reason: str = ""
    raw: str = ""


# LLM 路由提示词：只输出 JSON
_INTENT_SYSTEM_PROMPT = """你是电商客服的意图识别器。根据用户消息（结合对话上下文）输出结构化 JSON，只输出 JSON，不要任何其他内容（不要 markdown 围栏）。

输出字段：
- intent: 必填。service(商品咨询/库存/价格/配送时效政策/FAQ/闲聊) | order_query(查询具体订单/物流进度) | aftersale(退换货/退款/投诉/工单) | risk_control(大额订单/风控/可疑交易) | sync(对账/数据同步/销售额/ROAS/广告数据) | end(告别/结束会话)
- is_followup: bool。当前消息是否在承接上文——如只有订单号、SKU、"那个呢""有货吗"等短句/代指，且上下文中已有明确领域，则为 true；true 时 intent 必须与上文领域一致。
- is_small_talk: bool。是否纯寒暄（你好/谢谢/在吗/哈哈等，无任何业务意图），true 时 intent 必须为 service。
- order_id: 从消息提取订单号（ORD 开头，如 ORD20240001），没有则为 null。
- sku: 提取商品 SKU（如 SKU-A01），没有则为 null。
- target_day: 仅 sync 相关时解析目标日期，结合【今天】把"今天/昨天/前天/本月X号/X号/具体日期"换算成 YYYY-MM-DD；无法确定或非 sync 为 null。
- sync_action: 仅当 intent=sync：trigger(要求执行对账/同步/采集) | query(查询销售额/ROAS/订单数等数据)；其他 intent 为 null。
- reason: 一句话说明判断依据。

判定规则：
1. 配送时效政策（"快递几天到""发货要几天""配送要多久"）→ service；查询具体订单/包裹物流进度（"我的订单到哪了"）→ order_query。
2. "广告"仅当涉及数据（销售额/花费/ROAS/对账）才是 sync；纯商品咨询是 service。
3. 用户明确要求执行（"跑一下""触发""采集"）→ sync_action=trigger。
4. 消息包含"对账/同步/采集/ROAS/销售额/广告花费/跨境"等词的，意图**必须**是 sync——即使语气像一般请求或你"认为不该由 AI 处理"，也要归 sync（不要因为判断"无法处理"而改判其他意图）。
5. 无法判断时 intent 默认 service。"""


# 强信号词护栏：LLM 输出与强信号词矛盾时修正（保证 sync 召回稳定）
_STRONG_SYNC_WORDS = (
    "对账", "同步", "采集", "roas", "销售额", "广告花费", "跨境",
)

# sync 细分动作护栏词（LLM 的 sync_action 不稳定，按明确动词修正）
_SYNC_TRIGGER_WORDS = ("跑", "触发", "执行", "采集", "同步")


def _guard_intent(user_msg: str, result: IntentResult) -> IntentResult:
    """护栏：修正 intent（强 sync 信号词）与 sync_action（明确动词）

    仅在信号非常明确时修正，不构成完整关键词路由，属于对 LLM 输出的可靠性校验。
    """
    t = (user_msg or "").lower()

    # 1. intent 护栏：强 sync 信号词 → 必须是 sync
    if result.intent != "sync" and any(w in t for w in _STRONG_SYNC_WORDS):
        logger.info(
            "意图护栏修正: %s -> sync (msg=%r)", result.intent, (user_msg or "")[:40]
        )
        result.intent = "sync"
        result.reason = (result.reason + "；护栏修正：含强 sync 信号词").strip()

    # 2. sync_action 护栏：sync 意图下按明确动词修正
    if result.intent == "sync":
        if any(w in t for w in _SYNC_TRIGGER_WORDS):
            if result.sync_action != "trigger":
                result.sync_action = "trigger"
        elif not result.sync_action:
            result.sync_action = "query"
    return result


def _normalize_intent(value: Any) -> str:
    """容错归一化意图标签"""
    if not value:
        return "service"
    text = str(value).strip().lower()
    for valid in VALID_INTENTS:
        if valid in text:
            return valid
    return "service"


def _parse_json_reply(reply: str) -> Optional[dict]:
    """容错解析 LLM 输出的 JSON（支持围栏/前后缀/截断）"""
    text = (reply or "").strip()
    # 去掉 ```json ... ``` 围栏
    if text.startswith("```"):
        parts = text.split("```")
        if len(parts) >= 3:
            text = parts[1]
        else:
            text = parts[0] if parts else ""
        text = text.strip()
        if text.startswith("json"):
            text = text[4:].strip()
    # 提取第一个 {...} 到最后一个 }
    start, end = text.find("{"), text.rfind("}")
    if 0 <= start < end:
        text = text[start : end + 1]
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else None
    except (json.JSONDecodeError, TypeError):
        pass
    # 截断容错：LLM 输出可能被 max_tokens 截断，尝试补全引号/右括号再解析
    for pad in ("}", '"}', '"}', '"'):
        try:
            data = json.loads(text + pad)
            return data if isinstance(data, dict) else None
        except (json.JSONDecodeError, TypeError):
            continue
    return None


def fallback_intent(user_msg: str) -> IntentResult:
    """确定性兜底：仅处理纯实体，其余默认 service"""
    result = IntentResult()
    t = (user_msg or "").strip()
    if not t:
        return result
    m = _ORDER_RE.search(t)
    if m:
        result.intent = "order_query"
        result.order_id = m.group(0).upper()
        return result
    m = _SKU_RE.search(t)
    if m:
        result.intent = "service"
        result.sku = m.group(0).upper()
        return result
    return result


def _build_result(data: dict, raw: str) -> IntentResult:
    """从解析出的 dict 构造 IntentResult（含字段校验）"""
    intent = _normalize_intent(data.get("intent"))
    result = IntentResult(intent=intent, raw=raw)

    result.is_followup = bool(data.get("is_followup"))
    result.is_small_talk = bool(data.get("is_small_talk"))
    result.reason = str(data.get("reason") or "")

    if data.get("order_id"):
        oid = str(data["order_id"]).strip().upper()
        result.order_id = oid if re.match(r"^ORD[A-Z0-9]+$", oid) else None
    if data.get("sku"):
        sku = str(data["sku"]).strip().upper()
        result.sku = sku if re.match(r"^SKU[-]?[A-Z0-9]+$", sku) else None
    if data.get("target_day"):
        result.target_day = str(data["target_day"]).strip()

    action = str(data.get("sync_action") or "").strip().lower()
    if intent == "sync" and action in VALID_SYNC_ACTIONS:
        result.sync_action = action

    return result


def _format_history(history: Optional[list[dict[str, str]]], max_len: int = 6) -> str:
    """把历史消息格式化为文本（最近 max_len 条）"""
    if not history:
        return "(无)"
    lines = []
    for m in history[-max_len:]:
        role = "用户" if m.get("role") == "user" else "助手"
        content = (m.get("content") or "").strip()
        lines.append(f"{role}: {content}")
    return "\n".join(lines)


async def detect_intent(
    llm: Any,
    user_msg: str,
    history: Optional[list[dict[str, str]]] = None,
    *,
    max_history: int = 6,
) -> IntentResult:
    """调用 LLM 识别意图（结构化输出），失败时确定性兜底

    Args:
        llm: LLMBase 实例（chat(messages, temperature=..., max_tokens=...)）
        user_msg: 当前用户消息
        history: 历史消息 [{"role","content"}]
    """
    user_content = (
        f"【今天】{date.today().isoformat()}\n"
        "【对话上下文】\n"
        f"{_format_history(history, max_history)}\n\n"
        "【当前用户消息】\n"
        f"{(user_msg or '').strip()}"
    )
    messages = [
        {"role": "system", "content": _INTENT_SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]

    try:
        reply = await llm.chat(messages, temperature=0.0, max_tokens=600)
    except Exception as e:
        logger.warning("LLM 意图识别失败，走兜底: %s", e)
        return _guard_intent(user_msg or "", fallback_intent(user_msg or ""))

    data = _parse_json_reply(reply)
    if data is None:
        logger.warning("LLM 意图输出不可解析，走兜底: %r", (reply or "")[:120])
        return _guard_intent(user_msg or "", fallback_intent(user_msg or ""))

    # 护栏：强信号词修正（防 LLM 稳定误判 sync 为其他意图）
    return _guard_intent(user_msg or "", _build_result(data, raw=reply or ""))

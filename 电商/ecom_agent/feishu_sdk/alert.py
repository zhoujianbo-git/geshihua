"""飞书 webhook 告警 + diff 落库

飞书消息 = 数据模板（订单/支付/广告）+ 差异告警模板 + LLM 自然语言解读
high：@所有人；medium：普通文本；low：跳过
"""
from __future__ import annotations
import json
from collections import Counter
from datetime import date, datetime
from typing import Any, Optional
import httpx
from config.log_config import get_logger
from config.settings import get_settings
from business.reconcile.base import ReconcileDiff
from business.sync_data.db import get_db_session
from business.sync_data.models import ReconcileDiffRecord

logger = get_logger("sync.alert")

_STATUS_MAP = {"shipped": "已发货", "pending": "待发货", "cancelled": "已取消"}
_METHOD_MAP = {"alipay": "支付宝", "wechat": "微信", "visa": "Visa信用卡", "unknown": "未知"}

_DETAIL_LIMIT = 5


def save_diffs(diffs: list[ReconcileDiff]) -> int:
    """diff 落库，返回条数"""
    if not diffs:
        return 0
    session = get_db_session()
    try:
        for d in diffs:
            rec = ReconcileDiffRecord(
                rule=d.rule, platform=d.platform, diff_key=d.diff_key,
                diff_type=d.diff_type, expected=d.expected, actual=d.actual,
                severity=d.severity, detail=json.dumps(d.detail, ensure_ascii=False),
            )
            session.add(rec)
        session.commit()
        return len(diffs)
    finally:
        session.close()


# ──────────────────────────────────────────────
# 1a. 订单数据模板
# ──────────────────────────────────────────────

def _format_orders_report(orders: list[dict], synced_at: str = "") -> str:
    """订单标准格式模板"""
    platforms = sorted(set(o.get("platform", "") for o in orders))
    total_qty = sum(o.get("qty", 0) for o in orders)
    total_amount = sum(o.get("amount", 0) for o in orders)
    currency = orders[0].get("currency", "USD") if orders else "USD"

    lines: list[str] = []
    lines.append("【订单同步审批结果：已通过 ✅】")
    lines.append(f"本次同步平台：{' / '.join(platforms) if platforms else '-'}")
    lines.append(f"同步时间：{synced_at or datetime.utcnow().isoformat(timespec='seconds')}")
    lines.append(f"订单总条数：{len(orders)}单")
    lines.append(f"商品总数量：{total_qty}件")
    lines.append(f"订单总金额：{total_amount:.2f} {currency}")
    lines.append("")
    lines.append(f"====订单明细清单（最多展示 {_DETAIL_LIMIT} 条）====")
    for i, o in enumerate(orders[:_DETAIL_LIMIT], 1):
        oid = o.get("platform_order_id", "-")
        sku = o.get("sku", "-")
        qty = o.get("qty", 0)
        amt = o.get("amount", 0)
        ot = o.get("order_time", "待补齐")
        st = _STATUS_MAP.get(o.get("status", ""), o.get("status", "-"))
        lines.append(f"{i}、订单号：{oid}")
        lines.append(f"SKU：{sku} | 数量：{qty}件 | 金额：{amt:.2f} {currency}")
        lines.append(f"下单时间：{ot} | 订单状态：{st}")
    if len(orders) > _DETAIL_LIMIT:
        lines.append(f"...还有 {len(orders) - _DETAIL_LIMIT} 单未展示")
    lines.append("")
    return "\n".join(lines)


# ──────────────────────────────────────────────
# 1b. 支付数据模板
# ──────────────────────────────────────────────

def _format_payments_report(payments: list[dict], synced_at: str = "") -> str:
    """支付标准格式模板"""
    platforms = sorted(set(p.get("platform", "") for p in payments))
    total_amount = sum(p.get("amount", 0) for p in payments)
    currency = payments[0].get("currency", "USD") if payments else "USD"
    method_counter = Counter(p.get("pay_method", "unknown") for p in payments)
    method_str = " / ".join(
        f"{_METHOD_MAP.get(m, m)} {c}笔" for m, c in method_counter.most_common()
    )

    lines: list[str] = []
    lines.append("【支付同步审批结果：已通过 ✅】")
    lines.append(f"本次同步平台：{' / '.join(platforms) if platforms else '-'}")
    lines.append(f"同步时间：{synced_at or datetime.utcnow().isoformat(timespec='seconds')}")
    lines.append(f"支付总条数：{len(payments)}笔")
    lines.append(f"支付总金额：{total_amount:.2f} {currency}")
    lines.append(f"支付方式分布：{method_str if method_str else '-'}")
    lines.append("")
    lines.append(f"====支付明细清单（最多展示 {_DETAIL_LIMIT} 条）====")
    for i, p in enumerate(payments[:_DETAIL_LIMIT], 1):
        oid = p.get("platform_order_id", "-")
        amt = p.get("amount", 0)
        method = _METHOD_MAP.get(p.get("pay_method", ""), p.get("pay_method", "-"))
        pt = p.get("pay_time", "待补齐")
        lines.append(f"{i}、订单号：{oid}")
        lines.append(f"支付金额：{amt:.2f} {currency} | 支付方式：{method}")
        lines.append(f"支付时间：{pt}")
    if len(payments) > _DETAIL_LIMIT:
        lines.append(f"...还有 {len(payments) - _DETAIL_LIMIT} 笔未展示")
    lines.append("")
    return "\n".join(lines)


# ──────────────────────────────────────────────
# 1c. 广告花费数据模板
# ──────────────────────────────────────────────

def _format_ad_spends_report(ad_spends: list[dict], synced_at: str = "") -> str:
    """广告花费标准格式模板"""
    platforms = sorted(set(a.get("platform", "") for a in ad_spends))
    total_spend = sum(a.get("spend", 0) for a in ad_spends)
    total_clicks = sum(a.get("clicks", 0) for a in ad_spends)
    total_imp = sum(a.get("impressions", 0) for a in ad_spends)
    currency = "USD"

    lines: list[str] = []
    lines.append("【广告花费同步审批结果：已通过 ✅】")
    lines.append(f"本次同步平台：{' / '.join(platforms) if platforms else '-'}")
    lines.append(f"同步时间：{synced_at or datetime.utcnow().isoformat(timespec='seconds')}")
    lines.append(f"广告花费总条数：{len(ad_spends)}条")
    lines.append(f"广告总花费：{total_spend:.2f} {currency}")
    lines.append(f"总点击数：{total_clicks}次")
    lines.append(f"总展示数：{total_imp}次")
    lines.append("")
    lines.append(f"====广告花费明细清单（最多展示 {_DETAIL_LIMIT} 条）====")
    for i, a in enumerate(ad_spends[:_DETAIL_LIMIT], 1):
        sku = a.get("sku", "-")
        spend = a.get("spend", 0)
        clicks = a.get("clicks", 0)
        imp = a.get("impressions", 0)
        sd = a.get("spend_date", "待补齐")
        lines.append(f"{i}、SKU：{sku}")
        lines.append(f"花费：{spend:.2f} {currency} | 点击：{clicks}次 | 展示：{imp}次")
        lines.append(f"花费日期：{sd}")
    if len(ad_spends) > _DETAIL_LIMIT:
        lines.append(f"...还有 {len(ad_spends) - _DETAIL_LIMIT} 条未展示")
    lines.append("")
    return "\n".join(lines)


# ──────────────────────────────────────────────
# 1d. 差异告警模板
# ──────────────────────────────────────────────

def _build_alert_template(diffs: list[ReconcileDiff], day_str: str, severity: str) -> str:
    """差异告警标准格式模板"""
    platforms = sorted(set(d.platform for d in diffs))
    rules = sorted(set(d.rule for d in diffs))

    if severity == "high":
        icon = "🚨"
        label = "对账异常告警"
    else:
        icon = "⚠️"
        label = "对账观察提醒"

    lines: list[str] = []
    lines.append(f"{icon}【{label} - {day_str}】")
    lines.append("")
    lines.append("━━━ 数据概览 ━━━")
    lines.append(f"涉及平台：{' / '.join(platforms) if platforms else '-'}")
    lines.append(f"对账规则：{' / '.join(rules) if rules else '-'}")
    lines.append(f"差异总数：{len(diffs)} 条（{severity} 级）")
    lines.append("")

    limit = 5 if severity == "high" else 3
    lines.append(f"━━━ 差异明细（最多展示 {limit} 条）━━━━")
    for i, d in enumerate(diffs[:limit], 1):
        expected_str = f"期望 {d.expected}" if d.expected else "无"
        actual_str = f"实际 {d.actual}" if d.actual else "无"
        reason = d.detail.get("reason", "")
        lines.append(f"{i}. [{d.platform}] {d.diff_key}")
        lines.append(f"   类型：{d.diff_type} | {expected_str} | {actual_str}")
        if reason:
            lines.append(f"   说明：{reason}")
    if len(diffs) > limit:
        lines.append(f"   ...还有 {len(diffs) - limit} 条未展示")
    lines.append("")
    return "\n".join(lines)


# ──────────────────────────────────────────────
# 2. LLM 生成自然语言解读
# ──────────────────────────────────────────────

_LLM_SYSTEM_PROMPT = """你是一名跨境电商数据对账分析师。
根据对账差异数据，生成一段简洁的中文解读，包含：
1. 差异概述（几句话总结）
2. 可能原因分析
3. 建议跟进动作

要求：
- 控制在 150 字以内
- 语气专业、简洁，不要寒暄
- 直接输出分析内容，不要加标题或 markdown 格式
"""


def _build_llm_user_msg(diffs: list[ReconcileDiff], day_str: str) -> str:
    """构造 LLM 输入：把 diffs 压缩成结构化摘要"""
    summary_lines = [f"日期：{day_str}", f"差异条数：{len(diffs)}", "差异列表："]
    for d in diffs[:8]:
        reason = d.detail.get("reason", "")
        summary_lines.append(
            f"- [{d.platform}] {d.diff_key} | {d.diff_type} | "
            f"期望={d.expected} 实际={d.actual} | {reason}"
        )
    return "\n".join(summary_lines)


async def _generate_llm_summary(diffs: list[ReconcileDiff], day_str: str) -> str:
    """调用 LLM 生成自然语言解读

    失败时返回空字符串（降级为纯模板推送）。
    """
    try:
        from llm_adapter.llm_factory import create_llm
        llm = create_llm()
        user_msg = _build_llm_user_msg(diffs, day_str)
        messages = [
            {"role": "system", "content": _LLM_SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ]
        summary = await llm.chat(messages, temperature=0.3, max_tokens=300)
        logger.info(f"飞书告警 LLM 解读生成成功 len={len(summary)}")
        return summary.strip()
    except Exception as e:
        logger.warning(f"飞书告警 LLM 解读生成失败，降级纯模板: {e}")
        return ""


# ──────────────────────────────────────────────
# 3. 组合推送：数据模板 + 告警模板 + LLM → 飞书
# ──────────────────────────────────────────────

async def _send_feishu(url: str, payload: dict) -> None:
    """发送飞书消息"""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(url, json=payload)
            logger.info(
                f"飞书推送 status={resp.status_code} body={resp.text[:200]}"
            )
            if resp.status_code >= 400:
                logger.error(f"飞书推送失败 status={resp.status_code}")
    except Exception as e:
        logger.error(f"飞书推送异常: {e}")


async def push_sync_report(
    orders: list[dict],
    payments: list[dict],
    ad_spends: list[dict],
    diffs: list[ReconcileDiff],
    day: Optional[date] = None,
) -> None:
    """推送完整数据同步报告到飞书

    消息 1：数据模板（订单 + 支付 + 广告）
    消息 2：差异告警模板 + LLM 解读（high @所有人 / medium 普通文本）
    """
    s = get_settings()
    url = s.FEISHU_WEBHOOK_URL
    if not url:
        logger.warning("FEISHU_WEBHOOK_URL 未配置，跳过告警")
        return

    day_str = day.isoformat() if day else "最近"
    synced_at = ""
    if orders:
        synced_at = orders[0].get("synced_at", "")
    elif payments:
        synced_at = payments[0].get("synced_at", "")
    elif ad_spends:
        synced_at = ad_spends[0].get("synced_at", "")

    # ── 消息 1：数据同步报告 ──
    sections: list[str] = []
    if orders:
        sections.append(_format_orders_report(orders, synced_at))
    if payments:
        sections.append(_format_payments_report(payments, synced_at))
    if ad_spends:
        sections.append(_format_ad_spends_report(ad_spends, synced_at))
    if sections:
        text = "\n".join(sections)
        payload = {"msg_type": "text", "content": {"text": text}}
        await _send_feishu(url, payload)

    # ── 消息 2：差异告警 ──
    high = [d for d in diffs if d.severity == "high"]
    medium = [d for d in diffs if d.severity == "medium"]
    if not high and not medium:
        return

    if high:
        template = _build_alert_template(high, day_str, "high")
        llm_summary = await _generate_llm_summary(high, day_str)
        alert_sections = [template]
        if llm_summary:
            alert_sections.append("━━━ AI 解读 ━━━")
            alert_sections.append(llm_summary)
        text = "\n".join(alert_sections)
        payload = {"msg_type": "text", "content": {"text": text}, "at": {"isAtAll": True}}
        await _send_feishu(url, payload)

    if medium:
        template = _build_alert_template(medium, day_str, "medium")
        llm_summary = await _generate_llm_summary(medium, day_str)
        alert_sections = [template]
        if llm_summary:
            alert_sections.append("━━━ AI 解读 ━━━")
            alert_sections.append(llm_summary)
        text = "\n".join(alert_sections)
        payload = {"msg_type": "text", "content": {"text": text}}
        await _send_feishu(url, payload)


# 向后兼容：旧接口只推差异告警
async def push_diff_alert(diffs: list[ReconcileDiff], day: Optional[date] = None) -> None:
    """推送 diff 飞书告警（向后兼容接口）"""
    s = get_settings()
    url = s.FEISHU_WEBHOOK_URL
    if not url:
        return

    day_str = day.isoformat() if day else "最近"
    high = [d for d in diffs if d.severity == "high"]
    medium = [d for d in diffs if d.severity == "medium"]
    if not high and not medium:
        return

    if high:
        template = _build_alert_template(high, day_str, "high")
        llm_summary = await _generate_llm_summary(high, day_str)
        alert_sections = [template]
        if llm_summary:
            alert_sections.append("━━━ AI 解读 ━━━")
            alert_sections.append(llm_summary)
        text = "\n".join(alert_sections)
        payload = {"msg_type": "text", "content": {"text": text}, "at": {"isAtAll": True}}
        await _send_feishu(url, payload)

    if medium:
        template = _build_alert_template(medium, day_str, "medium")
        llm_summary = await _generate_llm_summary(medium, day_str)
        alert_sections = [template]
        if llm_summary:
            alert_sections.append("━━━ AI 解读 ━━━")
            alert_sections.append(llm_summary)
        text = "\n".join(alert_sections)
        payload = {"msg_type": "text", "content": {"text": text}}
        await _send_feishu(url, payload)


# ──────────────────────────────────────────────
# 4. 构造完整对账回复文本（不推送，仅返回文本）
#    供 callback_api 调用，由 dialog._send_text 推送到原对话窗口
# ──────────────────────────────────────────────

async def build_sync_report(
    orders: list[dict],
    payments: list[dict],
    ad_spends: list[dict],
    diffs: list[ReconcileDiff],
    day: Optional[date] = None,
) -> dict:
    """构造完整对账报告（文本 + 飞书卡片，共享一次 LLM 解读）

    返回 {"text": str, "card": dict|None}
    - text: 纯文本（HTTP 通道 / 卡片降级时用）
    - card: 飞书 interactive 卡片（飞书通道推送用，无 diff 时也为卡片）
    由调用方按通道选择推送格式。
    """
    day_str = day.isoformat() if day else "最近"

    # ── 数据概览统计 ──
    stats = {
        "orders": len(orders),
        "payments": len(payments),
        "ad_spends": len(ad_spends),
        "orders_amount": sum(float(o.get("amount", 0)) for o in orders),
        "payments_amount": sum(float(p.get("amount", 0)) for p in payments),
        "ad_spend_total": sum(float(a.get("spend", 0)) for a in ad_spends),
    }
    high = [d for d in diffs if d.severity == "high"]
    medium = [d for d in diffs if d.severity == "medium"]

    # ── AI 解读（仅有 diff 时调 LLM） ──
    llm_summary: Optional[str] = None
    if diffs:
        try:
            llm_summary = await _generate_llm_summary(diffs, day_str)
        except Exception:
            llm_summary = None

    data = {
        "day_str": day_str,
        "stats": stats,
        "high": high,
        "medium": medium,
        "llm_summary": llm_summary,
    }
    return {"text": _format_report_text(data), "card": _format_report_card(data)}


def _format_report_text(data: dict) -> str:
    """从报告数据拼纯文本（与旧 build_sync_report_reply 输出一致）"""
    day_str = data["day_str"]
    stats = data["stats"]
    high = data["high"]
    medium = data["medium"]
    llm_summary = data["llm_summary"]

    sections: list[str] = [f"【{day_str} 对账已完成 ✅】", ""]
    sections.append("━━━ 数据概览 ━━━")
    sections.append(f"订单数：{stats['orders']}（总金额 {stats['orders_amount']:.2f}）")
    sections.append(f"支付笔数：{stats['payments']}（总金额 {stats['payments_amount']:.2f}）")
    sections.append(f"广告花费条数：{stats['ad_spends']}（总花费 {stats['ad_spend_total']:.2f}）")
    sections.append("")
    if not high and not medium:
        sections.append("━━━ 差异告警 ━━━")
        sections.append("✅ 无差异，数据全部匹配")
        sections.append("")
    else:
        if high:
            sections.append(_build_alert_template(high, day_str, "high"))
            sections.append("")
        if medium:
            sections.append(_build_alert_template(medium, day_str, "medium"))
            sections.append("")
    if llm_summary:
        sections.append("━━━ AI 解读 ━━━")
        sections.append(llm_summary)
    return "\n".join(sections)


def _format_report_card(data: dict) -> dict:
    """从报告数据构造飞书 interactive 卡片 JSON（保守版，兼容性优先）

    结构：header（按告警级别变色）+ 指标字段 + 金额行 + 告警明细 + AI 解读。
    注意：只用飞书 lark_md 稳定语法（**加粗**/纯文本/emoji），
    不使用 HTML font 标签与特殊符号，避免 parse card json err (200621)。
    """
    day_str = data["day_str"]
    stats = data["stats"]
    high = data["high"]
    medium = data["medium"]
    llm_summary = data["llm_summary"]

    # header 模板：有 high 红 / 有 medium 橙 / 正常绿
    if high:
        tpl = "red"
    elif medium:
        tpl = "orange"
    else:
        tpl = "green"

    elements: list[dict] = [
        {
            "tag": "div",
            "fields": [
                {"is_short": True, "text": {"tag": "lark_md", "content": f"**订单数**\n{stats['orders']}"}},
                {"is_short": True, "text": {"tag": "lark_md", "content": f"**支付数**\n{stats['payments']}"}},
                {"is_short": True, "text": {"tag": "lark_md", "content": f"**广告条数**\n{stats['ad_spends']}"}},
                {"is_short": True, "text": {"tag": "lark_md", "content": f"**差异**\n{len(high) + len(medium)}（高{len(high)} 中{len(medium)}）"}},
            ],
        },
        {"tag": "hr"},
        {
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": (
                    f"**订单金额** {stats['orders_amount']:.2f} USD\n"
                    f"**支付金额** {stats['payments_amount']:.2f} USD\n"
                    f"**广告花费** {stats['ad_spend_total']:.2f} USD"
                ),
            },
        },
    ]

    # 告警明细（high 红色 emoji / medium 橙色 emoji，最多各 6 条）
    alert_lines: list[str] = []
    for sev, items, mark in (("high", high, "🔴 异常"), ("medium", medium, "🟠 观察")):
        if not items:
            continue
        for d in items[:6]:
            line = f"{mark} [{d.platform}] {d.diff_type} {d.diff_key}"
            reason = d.detail.get("reason", "")
            if reason:
                line += f" - {reason[:40]}"
            alert_lines.append(line)
    if alert_lines:
        elements.append({"tag": "hr"})
        elements.append({"tag": "div", "text": {"tag": "lark_md", "content": "\n".join(alert_lines)}})

    if llm_summary:
        elements.append({"tag": "note", "elements": [{"tag": "plain_text", "content": f"AI 解读：{llm_summary[:500]}"}]})

    return {
        "config": {"wide_screen_mode": True},
        "header": {"template": tpl, "title": {"tag": "plain_text", "content": f"{day_str} 对账报告"}},
        "elements": elements,
    }


async def build_sync_report_reply(
    orders: list[dict],
    payments: list[dict],
    ad_spends: list[dict],
    diffs: list[ReconcileDiff],
    day: Optional[date] = None,
) -> str:
    """向后兼容：只返回纯文本（新逻辑统一走 build_sync_report）"""
    report = await build_sync_report(orders, payments, ad_spends, diffs, day=day)
    return report["text"]

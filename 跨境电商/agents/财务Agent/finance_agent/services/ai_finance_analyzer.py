"""
AI 财务分析服务
──────────────────────────────────────────
调用大模型对采购数据进行智能分析：
  - 采购合理性评估
  - 预算风险预警
  - 品类集中度分析
  - 优化建议生成
"""
import requests
import json
import logging
from typing import Dict, Any, List, Optional

from finance_agent.core.config import finance_config

logger = logging.getLogger("ai_finance")

# AI 财务分析 Prompt 模板
FINANCE_ANALYSIS_PROMPT = """你是一家跨境电商美妆企业的**AI财务分析师**。
请根据以下采购数据，进行专业的财务分析。

【本次采购数据】
- 审核单号：{review_id}
- 采购商品数：{item_count} 个SKU
- 总采购量：{total_qty} 件
- 总采购金额：¥{total_cost:,.2f}
- 品类分布：{category_distribution}

【预算状况】
- 月度预算额度：¥{monthly_budget:,.2f}
- 本月已使用：¥{used_budget:,.2f}
- 本次采购后剩余：¥{remaining:,.2f}
- 预算使用率：{usage_pct}%

【采购明细】
{items_detail}

请按以下结构输出分析（JSON格式）：

{{
  "risk_level": "low/medium/high/critical",
  "risk_summary": "一句话风险概述",
  "analysis": [
    {{"dimension": "采购合理性", "score": 85, "detail": "分析内容..."}},
    {{"dimension": "预算健康度", "score": 70, "detail": "分析内容..."}},
    {{"dimension": "品类集中度", "score": 90, "detail": "分析内容..."}},
    {{"dimension": "供应商风险", "score": 75, "detail": "分析内容..."}}
  ],
  "anomalies": ["检测到的异常项"],
  "suggestions": ["具体可执行的优化建议"],
  "conclusion": "最终结论，是否建议拨款"
}}

只输出JSON，不要输出其他内容。"""


def _build_chat_completion_url(base_url: str) -> str:
    """把 OpenAI-compatible base URL 规范成完整 chat/completions 地址。"""
    url = (base_url or "").strip().rstrip("/")
    if not url:
        url = "https://api.deepseek.com"
    if url.endswith("/chat/completions"):
        return url
    return f"{url}/chat/completions"


def _fallback_analysis(
    total_cost: float,
    total_qty: int,
    item_count: int,
    category_map: Dict[str, Dict],
    budget_info: Dict,
) -> Dict:
    """规则兜底：LLM 不可用时仍返回结构化财务分析。"""
    monthly_budget = float(budget_info.get("monthly_budget", 0) or 0)
    used_budget = float(budget_info.get("used_budget", 0) or 0)
    remaining = float(budget_info.get("remaining_budget", 0) or 0)
    usage_pct = float(budget_info.get("usage_pct", 0) or 0)

    top_category = max(
        category_map.items(),
        key=lambda item: item[1]["cost"],
        default=("未分类", {"cost": 0.0, "count": 0}),
    )
    top_category_cost = float(top_category[1]["cost"] or 0)
    top_category_pct = top_category_cost / max(total_cost, 1) * 100
    over_budget = monthly_budget > 0 and remaining < total_cost

    if over_budget or usage_pct >= 90:
        risk_level = "critical"
    elif usage_pct >= 70 or top_category_pct >= 65:
        risk_level = "high"
    elif usage_pct >= 50 or top_category_pct >= 45:
        risk_level = "medium"
    else:
        risk_level = "low"

    budget_score = max(0, min(100, round(100 - usage_pct)))
    category_score = max(20, min(100, round(100 - top_category_pct)))
    reason_score = 78
    supplier_score = 70

    if risk_level in ("high", "critical"):
        risk_summary = (
            f"本次采购预算占用率 {usage_pct}%，"
            f"最大品类 {top_category[0]} 占 {top_category_pct:.1f}%，存在资金和品类集中风险。"
        )
    else:
        risk_summary = (
            f"本次采购预算使用率 {usage_pct}%，"
            f"最大品类 {top_category[0]} 占 {top_category_pct:.1f}%，整体风险可控。"
        )

    anomalies = []
    if over_budget:
        anomalies.append(
            f"本次采购金额 ¥{total_cost:,.2f} 已超过预算剩余 ¥{remaining:,.2f}"
        )
    if usage_pct >= 70:
        anomalies.append(f"预算使用率已达 {usage_pct}%，资金缓冲空间不足")
    if top_category_pct >= 50:
        anomalies.append(
            f"品类 {top_category[0]} 占采购金额 {top_category_pct:.1f}%，集中度偏高"
        )

    suggestions = [
        "复核金额占比最高的 SKU，确认采购数量、单价和需求依据",
        "集中度或预算占用偏高时，拆批采购以保留资金缓冲",
        "核对美妆标品效期、批次和库存周转，避免滞销占用资金",
    ]
    if not anomalies:
        suggestions.append("按现有预算节奏继续执行，仍建议保留下一批补货资金")

    conclusion = (
        f"本次采购 ¥{total_cost:,.2f}，预算使用率 {usage_pct}%，"
        f"风险等级 {risk_level}。"
        + (
            "建议暂缓拨款并核实预算与集中度风险。"
            if risk_level in ("high", "critical")
            else "建议按流程复核后拨款。"
        )
    )

    return {
        "risk_level": risk_level,
        "risk_summary": risk_summary,
        "analysis": [
            {
                "dimension": "采购合理性",
                "score": reason_score,
                "detail": f"{item_count} 个 SKU、总数量 {total_qty} 件，金额 ¥{total_cost:,.2f}，建议按采购申请明细复核。",
            },
            {
                "dimension": "预算健康度",
                "score": budget_score,
                "detail": f"本月预算 ¥{monthly_budget:,.2f}，已使用 ¥{used_budget:,.2f}，本次后占用率 {usage_pct}%。",
            },
            {
                "dimension": "品类集中度",
                "score": category_score,
                "detail": f"最大品类 {top_category[0]} 占采购金额 {top_category_pct:.1f}%。",
            },
            {
                "dimension": "供应商风险",
                "score": supplier_score,
                "detail": "当前按金额和品类判断，建议结合供应商账期、交期与历史履约情况复核。",
            },
        ],
        "anomalies": anomalies,
        "suggestions": suggestions,
        "conclusion": conclusion,
        "analysis_source": "rule_fallback",
    }


def _safe_score(value: Any) -> int:
    try:
        return max(0, min(100, round(float(value))))
    except (TypeError, ValueError):
        return 0


def _normalize_llm_result(result: Dict) -> Dict:
    """补全 LLM 返回字段，避免卡片端因字段缺失显示为空。"""
    risk_level = str(result.get("risk_level", "medium")).strip().lower()
    if risk_level not in ("low", "medium", "high", "critical", "unknown"):
        risk_level = "medium"
    result["risk_level"] = risk_level
    result.setdefault("risk_summary", f"AI 分析完成，风险等级：{risk_level}")
    result.setdefault("conclusion", "请结合预算与采购明细复核后决定是否拨款。")

    for key in ("analysis", "anomalies", "suggestions"):
        if not isinstance(result.get(key), list):
            result[key] = []

    normalized_analysis = []
    for item in result.get("analysis", []):
        if isinstance(item, dict):
            normalized_analysis.append(
                {
                    "dimension": str(item.get("dimension", "分析维度")),
                    "score": _safe_score(item.get("score", 0)),
                    "detail": str(item.get("detail", "")),
                }
            )
        else:
            normalized_analysis.append(
                {"dimension": "分析维度", "score": 0, "detail": str(item)}
            )
    result["analysis"] = normalized_analysis
    result["anomalies"] = [str(item) for item in result.get("anomalies", [])]
    result["suggestions"] = [str(item) for item in result.get("suggestions", [])]
    result["analysis_source"] = "llm"
    return result


def _call_llm(prompt: str) -> Optional[str]:
    """请求大模型API"""
    headers = {
        "Authorization": f"Bearer {finance_config.llm_api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": finance_config.llm_model_name,
        "temperature": 0.3,
        "messages": [{"role": "user", "content": prompt}]
    }
    try:
        resp = requests.post(
            _build_chat_completion_url(finance_config.llm_api_url),
            headers=headers,
            json=payload,
            timeout=30
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"].strip()
    except Exception as e:
        logger.error(f"LLM调用失败: {e}")
        return None


def analyze_procurement(
    review_id: str,
    items: List[Dict],
    total_qty: int,
    total_cost: float,
    budget_info: Dict,
) -> Dict:
    """
    AI 智能分析采购数据
    :param review_id: 审核单号
    :param items: 采购明细列表
    :param total_qty: 总数量
    :param total_cost: 总金额
    :param budget_info: 预算信息 {monthly_budget, used_budget, remaining_budget, usage_pct}
    :return: 结构化分析结果
    """
    # 构建品类分布
    category_map = {}
    for item in items:
        cat = item.get("category", "未分类")
        qty = item.get("human_modified_qty") or item.get("ai_suggested_qty", 0)
        cost = float(item.get("unit_cost", 0)) * qty
        if cat not in category_map:
            category_map[cat] = {"qty": 0, "cost": 0.0, "count": 0}
        category_map[cat]["qty"] += qty
        category_map[cat]["cost"] += cost
        category_map[cat]["count"] += 1

    category_distribution = "；".join(
        f"{cat}: {info['count']}个SKU, ¥{info['cost']:,.2f} ({info['cost']/max(total_cost,1)*100:.1f}%)"
        for cat, info in category_map.items()
    )

    # 构建明细摘要（最多10条）
    items_lines = []
    for item in items[:10]:
        name = item.get("sku_name", item.get("name", item.get("sku", "")))
        qty = item.get("human_modified_qty") or item.get("ai_suggested_qty", 0)
        cost = float(item.get("unit_cost", 0)) * qty
        items_lines.append(f"  - {name}: {qty}件, ¥{cost:,.2f}")
    if len(items) > 10:
        items_lines.append(f"  ... 共{len(items)}项")
    items_detail = "\n".join(items_lines)

    # 构建 Prompt
    prompt = FINANCE_ANALYSIS_PROMPT.format(
        review_id=review_id,
        item_count=len(items),
        total_qty=total_qty,
        total_cost=total_cost,
        category_distribution=category_distribution,
        monthly_budget=budget_info.get("monthly_budget", 500000),
        used_budget=budget_info.get("used_budget", 0),
        remaining=budget_info.get("remaining_budget", 0),
        usage_pct=budget_info.get("usage_pct", 0),
        items_detail=items_detail,
    )

    # 调用 LLM
    logger.info(f"[AI财务] 开始分析: {review_id}")
    raw_response = _call_llm(prompt)
    result = None
    if raw_response:
        try:
            cleaned = raw_response.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("```")[1]
                if cleaned.startswith("json"):
                    cleaned = cleaned[4:]
            parsed = json.loads(cleaned)
            if isinstance(parsed, dict):
                result = _normalize_llm_result(parsed)
            else:
                logger.warning("[AI财务] LLM返回不是JSON对象，使用规则兜底分析")
        except json.JSONDecodeError:
            logger.warning("[AI财务] JSON解析失败，使用规则兜底分析")
            result = None

    if not result:
        logger.warning("[AI财务] LLM不可用或返回异常，使用规则兜底分析")
        result = _fallback_analysis(
            total_cost=total_cost,
            total_qty=total_qty,
            item_count=len(items),
            category_map=category_map,
            budget_info=budget_info,
        )

    logger.info(
        f"[AI财务] 分析完成: risk={result.get('risk_level')}, "
        f"suggestions={len(result.get('suggestions', []))}"
    )
    return result

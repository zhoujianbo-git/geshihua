"""
n8n Webhook 业务端点
──────────────────────────────────────────
本模块定义 n8n 流程节点通过 HTTP Request 调用的所有业务 API。
n8n 工作流中的每个"动作节点"都对应本文件中的一个端点。

调用链路：
  n8n Cron/手动触发
    → HTTP Request: /api/v1/n8n/webhook/query-inventory   (查本地仓库)
    → HTTP Request: /api/v1/n8n/webhook/ai-analysis       (AI 计算建议量)
    → Wait for Webhook: /api/v1/n8n/webhook/review-callback (等待人工审核)
    → IF 节点: 判断审批结果
    → HTTP Request: /api/v1/n8n/webhook/write-record      (写入采购记录)
    → HTTP Request: /api/v1/n8n/webhook/notify            (推送消息通知)
"""

import sys
import math
from pathlib import Path

# 项目根目录加入 sys.path
_project_root = str(Path(__file__).resolve().parent.parent.parent.parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime
import logging

# 文本筛选解析服务
from procurement_agent.services.text_filter_parser import parse_text_filter

from config.config import n8n_config
import json
import os as _os

from procurement_agent.core.db import execute_query, execute_insert
from procurement_agent.services.inventory_service import inventory_service
from procurement_agent.services.feishu_service import feishu_service

logger = logging.getLogger("n8n_webhook")

router = APIRouter(prefix="/api/v1/n8n/webhook", tags=["n8n-Webhook 业务端点"])

# 公网后端地址（Cloudflare Tunnel），用于生成飞书卡片里用户可点击的链接（Excel下载等）
PUBLIC_BACKEND_URL = _os.getenv("PUBLIC_BACKEND_URL", "http://localhost:9004")


@router.post("/debug-echo")
async def debug_echo(request: Request):
    """调试端点：回显n8n发送的原始请求"""
    body = await request.body()
    content_type = request.headers.get("content-type", "")
    logger.info(f"[DEBUG] Content-Type: {content_type}")
    logger.info(f"[DEBUG] Body ({len(body)} bytes): {body[:2000]}")
    return {
        "content_type": content_type,
        "body_size": len(body),
        "body_preview": body.decode("utf-8", errors="replace")[:2000],
        "body_json": json.loads(body) if body else None
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  请求/响应 数据模型
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class InventoryQueryRequest(BaseModel):
    """库存查询请求 — n8n“本地仓库”节点传入"""
    category_list: List[str] = []      # 品类过滤，空数组=全品类
    goods_type: str = "old"            # old=在售老品 / new=待上架新品
    safety_stock_days: int = 7         # 安全库存天数
    # 透传字段：驳回重触发时由 n8n 传入，原样返回给 AI 分析节点
    human_override: dict = {}
    reject_reason: str = ""
    source_review_id: str = ""


class SkuInventoryItem(BaseModel):
    """单个 SKU 库存数据"""
    sku: str
    name: str
    category: str
    current_stock: int
    in_transit: int
    safety_stock: int
    daily_sales_avg: float = 0.0       # 日均销量
    unit_cost: float = 0.0
    warehouse: str = ""
    supplier: str = ""


class AiAnalysisRequest(BaseModel):
    """AI 分析请求 — n8n"智能问答"节点传入"""
    sku_list: List[SkuInventoryItem]   # 库存数据（上一步查到的）
    business_type: str = "restock"     # restock=老品补货 / new_product=新品备货
    safety_stock_days: int = 7
    human_override: dict = {}          # 审核人修改建议 {sku: qty}，驳回后重触发时传入
    reject_reason: str = ""            # 驳回原因（可选，记录到审核单备注）
    source_review_id: str = ""         # 来源审核单号（驳回重触发时关联）
    text_filter: str = ""              # 文本筛选条件（飞书多维表格 / 手动输入）


class AiSuggestionItem(BaseModel):
    """AI 建议的单个 SKU 采购量"""
    sku: str
    name: str
    current_stock: int
    safety_stock: int
    suggested_quantity: int            # AI 建议采购量
    reason: str                        # 建议理由
    category: str = ""
    unit_cost: float = 0.0
    supplier: str = ""
    warehouse: str = ""
    daily_sales_avg: float = 0.0
    available_days: float = 0.0
    applied_rule: str = ""


class ReviewCreateRequest(BaseModel):
    """创建人工审核请求 — n8n“人工审核”节点传入"""
    suggestions: List[AiSuggestionItem]
    trigger_type: str = "schedule"     # schedule=定时 / manual=手动 / retrigger=驳回重算
    workflow_run_id: str = ""          # n8n 执行 ID，用于回调
    source_review_id: str = ""         # 来源审核单号（驳回重触发时关联）
    reject_reason: str = ""            # 驳回原因


class ReviewCallbackRequest(BaseModel):
    """人工审核回调 — 审批人在审核页面操作后调用"""
    review_id: str
    status: str                        # approved / rejected
    approver: str
    modifications: Dict[str, int] = {} # sku → 修改后的采购量
    comment: str = ""


class WriteRecordRequest(BaseModel):
    """写入采购记录请求 — n8n"飞书表格"节点传入"""
    records: List[Dict[str, Any]]
    review_id: str = ""
    source: str = "工作流自动生成"
    trigger_type: str = "schedule"


class NotifyRequest(BaseModel):
    """消息推送请求 — n8n"飞书消息"节点传入"""
    recipients: List[str] = []         # 飞书用户 ID 列表
    message: str = ""
    record_ids: List[str] = []         # 关联的采购记录 ID
    urgency: str = "normal"            # normal / urgent


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Webhook 端点实现
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.post("/query-inventory")
async def query_inventory(req: InventoryQueryRequest):
    """
    【n8n 节点：本地仓库查询】
    根据筛选条件从 MySQL 查询需要补货的商品库存
    
    n8n 中配置 HTTP Request 节点：
      Method: POST
      URL:    http://localhost:9002/api/v1/n8n/webhook/query-inventory
      Body:   { "category_list": [], "goods_type": "old", "safety_stock_days": 7 }
    
    返回数据将传递给下一个 n8n 节点（AI 分析）。
    """
    logger.info(
        f"[webhook] 库存查询请求 — "
        f"品类={req.category_list or '全品类'}, "
        f"类型={req.goods_type}, "
        f"安全库存天数={req.safety_stock_days}"
    )

    # 从 MySQL 查询需要补货的库存
    sku_list = inventory_service.get_sku_inventory(
        category_list=req.category_list,
        goods_type=req.goods_type,
        safety_stock_days=req.safety_stock_days
    )

    logger.info(f"[webhook] 库存查询完成，返回 {len(sku_list)} 条需补货 SKU")
    return {
        "code": 200,
        "data": {
            "sku_list": sku_list,
            "query_conditions": {
                "category_list": req.category_list,
                "goods_type": req.goods_type,
                "safety_stock_days": req.safety_stock_days
            },
            "total_count": len(sku_list),
            "queried_at": datetime.now().isoformat(),
            # 透传字段给下游 AI 分析节点
            "human_override": req.human_override,
            "reject_reason": req.reject_reason,
            "source_review_id": req.source_review_id
        }
    }


@router.post("/ai-analysis")
async def ai_analysis(req: AiAnalysisRequest):
    """
    【n8n 节点：AI 智能分析】
    接收库存数据 + 采购规则，计算每个 SKU 的建议采购量
    
    计算逻辑（结合采购规则表）：
      目标库存 = 安全库存 + 日均销量 × 安全天数
      建议采购量 = max(0, 目标库存 - 当前库存)
      向上取整到 batch_round 基数
      限制在 min_order_qty ~ max_order_qty 范围内

    文本筛选条件合并（text_filter）：
      当传入 text_filter 时，先调用 LLM 解析文本指令，
      再将解析结果应用到自动计算结果上（人工指令优先级高于 AI 自动计算）
    """
    logger.info(
        f"[webhook] AI 分析请求 — 收到 {len(req.sku_list)} 个 SKU"
        f"{f', 文本指令: {req.text_filter[:50]}...' if req.text_filter else ''}"
    )

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Step 0: 解析文本筛选条件（飞书多维表格 / 手动输入）
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    text_instructions = {}  # {sku: {"action": "skip|reduce|increase|set", "quantity": n, "reason": "..."}}
    if req.text_filter and req.text_filter.strip():
        sku_dicts = [s.dict() for s in req.sku_list]
        parsed = await parse_text_filter(req.text_filter, sku_dicts)
        for item in parsed:
            text_instructions[item["sku"]] = item
        logger.info(f"[webhook] 文本指令解析完成: {len(text_instructions)} 条 — {list(text_instructions.keys())}")

    suggestions = []
    for sku in req.sku_list:
        # 获取该品类适用的采购规则
        rules = inventory_service.get_rules(
            rule_type=req.business_type,
            category=sku.category
        )
        
        # 取第一条匹配规则，没有则用默认值
        rule = rules[0] if rules else {}
        safety_days = rule.get("safety_stock_days", req.safety_stock_days)
        min_qty = rule.get("min_order_qty", 50)
        max_qty = rule.get("max_order_qty", 5000)
        batch_round = rule.get("batch_round", 50)
        rule_name = rule.get("rule_name", "默认规则")

        # 计算目标库存和建议量
        target = sku.safety_stock + int(sku.daily_sales_avg * safety_days)
        effective = sku.current_stock  # 不含在途（保守策略）
        gap = max(0, target - effective)

        # 人工覆盖优先：审核人修改的 SKU 即使 AI 认为不需要补货也要纳入
        has_override = sku.sku in req.human_override
        # 文本指令检查
        text_cmd = text_instructions.get(sku.sku)
        has_text_skip = text_cmd and text_cmd.get("action") == "skip"

        if gap <= 0 and not has_override and not text_cmd:
            continue  # 不需要补货且无人工调整/文本指令，跳过

        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        #  文本指令优先级：skip > reduce/increase/set > AI 自动计算
        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        if text_cmd and not has_override:
            action = text_cmd.get("action", "")
            cmd_qty = text_cmd.get("quantity", 0)
            cmd_reason = text_cmd.get("reason", "文本指令")

            if action == "skip":
                # 文本指令要求跳过 → 建议量设为 0，保留记录但不采购
                gap = 0
                rule_name = f"（文本指令：{cmd_reason}）"
                logger.info(f"[webhook] SKU {sku.sku} 被文本指令跳过: {cmd_reason}")

            elif action == "set" and cmd_qty > 0:
                # 文本指令设置具体数量
                gap = cmd_qty
                rule_name = f"（文本指令设定{cmd_qty}件）"

            elif action == "reduce" and cmd_qty > 0:
                # 文本指令减少采购量
                gap = max(0, gap - cmd_qty)
                rule_name += f"（文本指令减少{cmd_qty}件）"

            elif action == "increase" and cmd_qty > 0:
                # 文本指令增加采购量
                gap = gap + cmd_qty
                rule_name += f"（文本指令增加{cmd_qty}件）"

        # 向上取整到 batch_round
        if batch_round > 0 and gap > 0 and not has_override and not has_text_skip:
            gap = math.ceil(gap / batch_round) * batch_round

        # 限制范围（人工覆盖/文本指令不受 min/max 限制）
        if not has_override and not text_cmd:
            gap = max(min_qty, min(gap, max_qty))

        # 可售天数
        available_days = round(sku.current_stock / sku.daily_sales_avg, 1) if sku.daily_sales_avg > 0 else 999

        # 如果审核人修改了该 SKU 的数量，使用人工值覆盖 AI 计算值
        if has_override:
            gap = req.human_override[sku.sku]
            rule_name += "（人工调整）"

        # 跳过建议量为 0 的（被文本指令标记为不采购的也保留，方便审核人看到）
        if gap == 0 and not has_text_skip and not has_override:
            continue

        # 构建 reason 文本
        if has_text_skip:
            reason_text = (
                f"⚠️ 文本指令标记为「不采购」: {text_cmd.get('reason', '')} | "
                f"AI原计算：当前库存 {sku.current_stock} 件，可售约 {available_days} 天，"
                f"安全库存 {sku.safety_stock} 件，建议补货量已调整为 0"
            )
        elif text_cmd:
            reason_text = (
                f"📝 文本指令已应用: {text_cmd.get('reason', '')} | "
                f"当前库存 {sku.current_stock} 件，可售约 {available_days} 天，"
                f"安全库存 {sku.safety_stock} 件，日均销量 {sku.daily_sales_avg} 件，"
                f"应用规则「{rule_name}」，最终建议采购 {gap} 件"
            )
        else:
            reason_text = (
                f"当前库存 {sku.current_stock} 件，可售约 {available_days} 天，"
                f"安全库存 {sku.safety_stock} 件，日均销量 {sku.daily_sales_avg} 件，"
                f"应用规则「{rule_name}」(安全{safety_days}天)，建议补货 {gap} 件"
            )

        suggestions.append({
            "sku": sku.sku,
            "name": sku.name,
            "category": sku.category,
            "current_stock": sku.current_stock,
            "safety_stock": sku.safety_stock,
            "daily_sales_avg": sku.daily_sales_avg,
            "unit_cost": sku.unit_cost,
            "supplier": sku.supplier,
            "warehouse": sku.warehouse,
            "suggested_quantity": gap,
            "available_days": available_days,
            "applied_rule": rule_name,
            "reason": reason_text,
            "text_instruction": text_cmd  # 附加文本指令信息（前端可展示）
        })

    logger.info(f"[webhook] AI 分析完成，生成 {len(suggestions)} 条建议")

    # 统计文本指令应用情况
    text_applied_count = sum(1 for s in suggestions if s.get("text_instruction"))
    text_skipped_count = sum(1 for s in suggestions if s.get("suggested_quantity") == 0 and s.get("text_instruction"))

    return {
        "code": 200,
        "data": {
            "suggestions": suggestions,
            "business_type": req.business_type,
            "safety_stock_days": req.safety_stock_days,
            "text_filter_applied": bool(text_instructions),
            "text_instructions_count": len(text_instructions),
            "text_applied_count": text_applied_count,
            "text_skipped_count": text_skipped_count,
            "analyzed_at": datetime.now().isoformat()
        }
    }


@router.post("/create-review")
async def create_review(request: Request):
    """
    【n8n 节点：创建人工审核】
    将 AI 建议结果写入 MySQL 待审核队列，等待审批人操作
    
    n8n 流程在此节点后应接 "Wait for Webhook" 节点，
    等待审核人通过 /api/v1/n8n/webhook/review-callback 回调继续流程。
    """
    # 记录原始请求
    raw_body = await request.body()
    content_type = request.headers.get("content-type", "")
    logger.info(f"[webhook] create-review raw Content-Type: {content_type}")
    logger.info(f"[webhook] create-review raw body ({len(raw_body)} bytes): {raw_body[:1000]}")
    
    try:
        body = json.loads(raw_body)
        req = ReviewCreateRequest(**body)
    except Exception as e:
        logger.error(f"[webhook] create-review 解析失败: {e}")
        logger.error(f"[webhook] raw body: {raw_body.decode('utf-8', errors='replace')[:2000]}")
        raise HTTPException(status_code=422, detail=str(e))
    logger.info(
        f"[webhook] 创建人工审核 — "
        f"共 {len(req.suggestions)} 条建议, "
        f"触发方式={req.trigger_type}, "
        f"n8n执行ID={req.workflow_run_id}"
    )

    review_id = f"REV-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    total_qty = sum(s.suggested_quantity for s in req.suggestions)

    # 写入审核主表
    execute_insert(
        """INSERT INTO review_records 
           (review_id, status, trigger_type, workflow_run_id, source_review_id, reject_reason,
            suggestion_count, total_suggested_qty, total_final_qty)
           VALUES (:review_id, 'pending', :trigger_type, :workflow_run_id,
                   :source_review_id, :reject_reason, :suggestion_count, :total_qty, :total_qty)""",
        {"review_id": review_id, "trigger_type": req.trigger_type,
         "workflow_run_id": req.workflow_run_id,
         "source_review_id": req.source_review_id,
         "reject_reason": req.reject_reason,
         "suggestion_count": len(req.suggestions), "total_qty": total_qty}
    )

    # 写入审核明细
    for s in req.suggestions:
        execute_insert(
            """INSERT INTO review_items 
               (review_id, sku, sku_name, category, current_stock, safety_stock, daily_sales_avg, ai_suggested_qty, reason)
               VALUES (:review_id, :sku, :sku_name, :category, :current_stock, :safety_stock, :daily_sales_avg, :qty, :reason)""",
            {"review_id": review_id, "sku": s.sku, "sku_name": s.name,
             "category": s.category, "current_stock": s.current_stock,
             "safety_stock": s.safety_stock, "daily_sales_avg": s.daily_sales_avg,
             "qty": s.suggested_quantity, "reason": s.reason}
        )

    # 记录工作流日志（可选，失败不影响主流程）
    try:
        if req.workflow_run_id:
            execute_insert(
                """INSERT INTO workflow_logs (workflow_run_id, node_name, action, detail)
                   VALUES (:run_id, 'create-review', 'success', :detail)""",
                {"run_id": req.workflow_run_id,
                 "detail": f'{{"review_id":"{review_id}","count":{len(req.suggestions)}}}'}
            )
    except Exception as e:
        logger.warning(f"[webhook] workflow_logs 写入失败（不影响主流程）: {e}")

    logger.info(f"[webhook] 审核记录已创建: {review_id}, 共{len(req.suggestions)}条建议")
    return {
        "code": 200,
        "data": {
            "review_id": review_id,
            "status": "pending",
            "suggestion_count": len(req.suggestions),
            "total_suggested_qty": total_qty,
            "workflow_run_id": req.workflow_run_id,
            "created_at": datetime.now().isoformat(),
            "review_url": f"/approvals?review_id={review_id}"
        }
    }


@router.post("/review-callback")
async def review_callback(req: ReviewCallbackRequest):
    """
    【n8n 节点：人工审核回调】
    审批人在前端审核页面操作后，前端调用此端点，
    此端点更新 MySQL 审核状态，n8n Wait for Webhook 收到响应后继续执行
    
    审批结果：
      - approved: 通过 → n8n 继续执行后续节点（写飞书、推消息）
      - rejected: 拒绝 → n8n IF 分支走拒绝路径，流程结束
    """
    logger.info(
        f"[webhook] 审核回调 — "
        f"review_id={req.review_id}, "
        f"status={req.status}, "
        f"审批人={req.approver}, "
        f"修改项={len(req.modifications)}"
    )

    now = datetime.now().isoformat()

    existing_review = execute_query(
        "SELECT status FROM review_records WHERE review_id = :review_id",
        {"review_id": req.review_id}
    )
    if not existing_review:
        return {
            "code": 404,
            "msg": f"审核记录不存在: {req.review_id}",
        }
    current_status = existing_review[0].get("status", "")
    if current_status != "pending":
        return {
            "code": 200,
            "data": {
                "review_id": req.review_id,
                "status": current_status,
                "already_processed": True,
                "message": f"审核单已处理，当前状态: {current_status}",
            },
            "msg": "已处理，跳过重复操作",
        }

    effective_modifications = dict(req.modifications)

    if req.status == "approved":
        # 应用人工修改的采购量
        for sku, qty in req.modifications.items():
            execute_insert(
                """UPDATE review_items SET human_modified_qty = :qty 
                   WHERE review_id = :review_id AND sku = :sku""",
                {"qty": qty, "review_id": req.review_id, "sku": sku}
            )

        # 最终数量统一取人工修改量，未修改的取 AI 建议量
        final_qty_rows = execute_query(
            """SELECT ai_suggested_qty, human_modified_qty
               FROM review_items WHERE review_id = :review_id""",
            {"review_id": req.review_id}
        )
        total_final = sum(
            (item.get("human_modified_qty") or item["ai_suggested_qty"])
            for item in final_qty_rows
        )

        # 更新审核主表状态
        execute_insert(
            """UPDATE review_records SET status='approved', approver=:approver,
               comment=:comment, total_final_qty=:total_final, reviewed_at=:now
               WHERE review_id=:review_id""",
            {"approver": req.approver, "comment": req.comment,
             "total_final": total_final, "now": now, "review_id": req.review_id}
        )
    else:
        # 拒绝 — 存储驳回原因 + 人工修改建议，自动重新触发工作流
        import json as _json
        if not effective_modifications:
            modified_rows = execute_query(
                """SELECT sku, ai_suggested_qty, human_modified_qty
                   FROM review_items WHERE review_id = :review_id
                     AND human_modified_qty IS NOT NULL
                     AND human_modified_qty <> ai_suggested_qty""",
                {"review_id": req.review_id}
            )
            effective_modifications = {
                row["sku"]: row["human_modified_qty"]
                for row in modified_rows
            }
        mods_json = _json.dumps(effective_modifications, ensure_ascii=False) if effective_modifications else ""
        execute_insert(
            """UPDATE review_records SET status='rejected', approver=:approver,
               comment=:comment, human_modifications=:mods, reject_reason=:comment,
               total_final_qty=0, reviewed_at=:now
               WHERE review_id=:review_id""",
            {"approver": req.approver, "comment": req.comment,
             "mods": mods_json, "now": now, "review_id": req.review_id}
        )
        # 驳回时也要更新 review_items 的人工修改量，确保 final_modifications 正确
        for sku, qty in effective_modifications.items():
            execute_insert(
                """UPDATE review_items SET human_modified_qty = :qty
                   WHERE review_id = :review_id AND sku = :sku""",
                {"qty": qty, "review_id": req.review_id, "sku": sku}
            )
        logger.info(f"[webhook] 已驳回: {req.review_id}, 修改建议={len(effective_modifications)}项")

    # 查询完整的审核明细（供 n8n 下游节点使用）
    items = execute_query(
        """SELECT sku, sku_name, category, current_stock, safety_stock, daily_sales_avg,
                  ai_suggested_qty, human_modified_qty, reason
           FROM review_items WHERE review_id = :review_id""",
        {"review_id": req.review_id}
    )
    for item in items:
        for k in ("daily_sales_avg",):
            if k in item and item[k] is not None:
                item[k] = float(item[k])

    # 构建 modifications（最终采购量：有人工修改用修改值，否则用AI建议值）
    final_modifications = {}
    for item in items:
        final_qty = item.get("human_modified_qty") or item["ai_suggested_qty"]
        final_modifications[item["sku"]] = final_qty

    # 查询审核主表信息
    review_record = execute_query(
        "SELECT * FROM review_records WHERE review_id = :review_id",
        {"review_id": req.review_id}
    )
    trigger_type = review_record[0].get("trigger_type", "manual") if review_record else "manual"

    logger.info(f"[webhook] 审核回调处理完成: {req.status}")

    feishu_result = None
    excel_filename = ""
    budget_result = None
    purchase_order_result = None
    finance_result = None

    if req.status == "rejected":
        try:
            feishu_result = await feishu_service.send_procurement_card(
                review_id=req.review_id,
                status="rejected",
                approver=req.approver,
                items=items,
                total_qty=0,
                comment=req.comment,
                trigger_type=trigger_type,
            )
            logger.info(f"[webhook] 驳回飞书通知发送结果: {feishu_result}")
        except Exception as exc:
            logger.error(f"[webhook] 驳回飞书通知发送失败: {exc}")
            feishu_result = {"code": 500, "msg": str(exc)}

    import httpx as _httpx  # 提前导入供 approved / rejected 两个分支使用

    # 审核通过后：生成Excel → 预算校验 → 创建采购单 → 飞书通知
    if req.status == "approved":
        total_final_qty = sum(
            (item.get("human_modified_qty") or item.get("ai_suggested_qty", 0))
            for item in items
        )

        # Step 1: 生成 Excel
        try:
            from procurement_agent.services.excel_service import excel_service
            excel_filename = excel_service.generate_review_excel(
                review_id=req.review_id,
                items=items,
                approver=req.approver,
                total_qty=total_final_qty
            )
            logger.info(f"[webhook] Excel 已生成: {excel_filename}")
        except Exception as e:
            logger.error(f"[webhook] Excel 生成失败: {e}")

        # Step 2: 预算校验
        try:
            async with _httpx.AsyncClient(timeout=10) as client:
                budget_resp = await client.post(
                    "http://localhost:9002/api/v1/procurement/finance/budget-check",
                    json={
                        "review_id": req.review_id,
                        "items": items,
                        "total_qty": total_final_qty
                    }
                )
                if budget_resp.status_code == 200:
                    budget_result = budget_resp.json().get("data")
                    logger.info(f"[webhook] 预算校验: {budget_result.get('passed')}")
        except Exception as e:
            logger.error(f"[webhook] 预算校验失败: {e}")

        # Step 3: 创建正式采购单
        try:
            async with _httpx.AsyncClient(timeout=10) as client:
                po_resp = await client.post(
                    "http://localhost:9002/api/v1/procurement/finance/create-purchase-order",
                    json={
                        "review_id": req.review_id,
                        "approver": req.approver,
                        "items": items,
                        "total_qty": total_final_qty,
                        "budget_check_passed": budget_result.get("passed", True) if budget_result else True,
                        "comment": req.comment
                    }
                )
                if po_resp.status_code == 200:
                    purchase_order_result = po_resp.json().get("data")
                    logger.info(f"[webhook] 采购单已生成: {purchase_order_result.get('purchase_order_id')}")
        except Exception as e:
            logger.error(f"[webhook] 采购单生成失败: {e}")

        # Step 4: 发送飞书通知（带 Excel 下载链接 + 预算结果 + 按钮）
        try:
            excel_download_url = ""
            if excel_filename:
                excel_download_url = f"{PUBLIC_BACKEND_URL}/api/v1/procurement/finance/export/{excel_filename}"

            feishu_result = await feishu_service.send_procurement_card(
                review_id=req.review_id,
                status="approved",
                approver=req.approver,
                items=items,
                total_qty=total_final_qty,
                comment=req.comment,
                trigger_type=trigger_type,
                excel_download_url=excel_download_url,
                budget_check_result=budget_result
            )
            logger.info(f"[webhook] 飞书通知发送结果: {feishu_result}")
        except Exception as e:
            logger.error(f"[webhook] 飞书通知发送失败: {e}")
            feishu_result = {"code": 500, "msg": str(e)}

        # Step 5: POST 全量数据到财务工作流（触发独立财务流程）
        finance_result = None
        try:
            from finance_agent.core.config import finance_config as _fc
            finance_webhook_url = _fc.n8n_finance_webhook
        except Exception:
            finance_webhook_url = "http://localhost:5678/webhook/finance/approval"

        try:
            purchase_total_cost = float((purchase_order_result or {}).get("total_cost", 0) or 0)
            budget_total_cost = float((budget_result or {}).get("total_cost", 0) or 0)
            item_total_cost = sum(
                float(item.get("unit_cost", 0)) *
                (item.get("human_modified_qty") or item.get("ai_suggested_qty", 0))
                for item in items
            )
            finance_total_cost = purchase_total_cost or budget_total_cost or item_total_cost
            finance_payload = {
                "review_id": req.review_id,
                "approver": req.approver,
                "comment": req.comment,
                "items": items,
                "total_qty": total_final_qty,
                "total_cost": finance_total_cost,
                "budget_check": budget_result,
                "purchase_order": purchase_order_result,
                "excel_filename": excel_filename,
                "trigger_type": trigger_type,
            }
            async with _httpx.AsyncClient(timeout=15) as client:
                fin_resp = await client.post(
                    finance_webhook_url,
                    json=finance_payload
                )
                if fin_resp.status_code == 200:
                    finance_result = fin_resp.json()
                    logger.info(f"[webhook] 财务工作流已触发: {req.review_id}")
                else:
                    finance_result = {"code": fin_resp.status_code, "msg": fin_resp.text[:200]}
                    logger.warning(f"[webhook] 财务工作流触发失败: HTTP {fin_resp.status_code}")
        except Exception as e:
            logger.error(f"[webhook] 财务工作流触发异常: {e}")
            finance_result = {"code": 500, "msg": str(e)}

        # Step 5b: 直接存入财务收件箱（确保财务系统始终收到数据）
        finance_inbox_result = None
        try:
            async with _httpx.AsyncClient(timeout=10) as client:
                inbox_payload = {
                    "review_id": req.review_id,
                    "approver": req.approver,
                    "comment": req.comment,
                    "items": items,
                    "total_qty": total_final_qty,
                    "total_cost": finance_payload.get("total_cost", 0),
                    "budget_check": budget_result,
                    "purchase_order": purchase_order_result,
                    "trigger_type": trigger_type,
                }
                inbox_resp = await client.post(
                    "http://localhost:9003/api/v1/finance/receive-procurement",
                    json=inbox_payload
                )
                if inbox_resp.status_code == 200:
                    finance_inbox_result = inbox_resp.json()
                    logger.info(f"[webhook] 财务收件箱已接收: {req.review_id}")
                else:
                    finance_inbox_result = {"code": inbox_resp.status_code, "msg": inbox_resp.text[:200]}
                    logger.warning(f"[webhook] 财务收件箱接收失败: HTTP {inbox_resp.status_code}")
        except Exception as e:
            logger.error(f"[webhook] 财务收件箱接收异常: {e}")
            finance_inbox_result = {"code": 500, "msg": str(e)}

        # Step 6: 发送飞书任务状态更新提醒（通知主管在飞书多维表格中修改任务状态）
        bitable_notify_result = None
        try:
            async with _httpx.AsyncClient(timeout=15) as client:
                notify_resp = await client.post(
                    "http://localhost:9002/api/v1/procurement/bitable/daily-notify",
                    json={"review_id": req.review_id}
                )
                if notify_resp.status_code == 200:
                    bitable_notify_result = notify_resp.json()
                    logger.info(f"[webhook] 飞书任务状态提醒已发送: {req.review_id}")
                else:
                    bitable_notify_result = {"code": notify_resp.status_code, "msg": notify_resp.text[:200]}
                    logger.warning(f"[webhook] 飞书任务状态提醒发送失败: HTTP {notify_resp.status_code}")
        except Exception as e:
            logger.error(f"[webhook] 飞书任务状态提醒异常: {e}")
            bitable_notify_result = {"code": 500, "msg": str(e)}

    # ── 驳回后直接调用后端 API 重新生成建议（绕过 n8n 表达式问题）──
    retrigger_result = None
    if req.status == "rejected" and effective_modifications:
        try:
            logger.info(f"[webhook] 驳回后直接重算: human_override={effective_modifications}")
            async with _httpx.AsyncClient(timeout=30.0) as client:
                # Step 1: 查询库存
                inv_resp = await client.post(
                    "http://localhost:9002/api/v1/n8n/webhook/query-inventory",
                    json={"category_list": [], "goods_type": "old", "safety_stock_days": 7}
                )
                sku_list = inv_resp.json().get("data", {}).get("sku_list", [])

                # Step 2: AI 分析（带 human_override）
                ai_resp = await client.post(
                    "http://localhost:9002/api/v1/n8n/webhook/ai-analysis",
                    json={
                        "sku_list": sku_list,
                    "business_type": "restock",
                    "safety_stock_days": 7,
                        "human_override": effective_modifications,
                        "reject_reason": req.comment,
                        "source_review_id": req.review_id
                    }
                )
                suggestions = ai_resp.json().get("data", {}).get("suggestions", [])

                # Step 3: 创建新审核单
                cr_resp = await client.post(
                    "http://localhost:9002/api/v1/n8n/webhook/create-review",
                    json={
                        "suggestions": suggestions,
                        "trigger_type": "retrigger",
                        "workflow_run_id": "",
                        "source_review_id": req.review_id,
                        "reject_reason": req.comment
                    }
                )
                cr_data = cr_resp.json().get("data", {})
                new_review_id = cr_data.get("review_id", "")
                retrigger_result = {
                    "new_review_id": new_review_id,
                    "suggestion_count": cr_data.get("suggestion_count", len(suggestions)),
                    "total_qty": cr_data.get("total_suggested_qty", 0),
                    "message": f"✅ 已携带修改建议重新生成，新审核单: {new_review_id}"
                }
                logger.info(f"[webhook] 重算完成: 新审核单={new_review_id}, 建议数={len(suggestions)}")
        except Exception as e:
            logger.error(f"[webhook] 重新生成失败: {e}")
            retrigger_result = {"message": f"重新生成异常: {str(e)}"}

    return {
        "code": 200,
        "data": {
            "review_id": req.review_id,
            "status": req.status,
            "approver": req.approver,
            "modifications": final_modifications,
            "comment": req.comment,
            "items": items,
            "feishu_result": feishu_result,
            "excel_filename": excel_filename,
            "budget_check": budget_result,
            "purchase_order": purchase_order_result,
            "finance_result": finance_result,
            "retrigger_result": retrigger_result,
            "reviewed_at": now
        }
    }


@router.post("/write-record")
async def write_record(req: WriteRecordRequest):
    """
    【n8n 节点：写入采购记录】
    审核通过后，将最终采购数据写入 MySQL + 飞书多维表格（双写）
    
    n8n 中此节点仅在 IF 判断审批通过后才执行。
    """
    logger.info(
        f"[webhook] 写入采购记录 — "
        f"共 {len(req.records)} 条, "
        f"来源={req.source}, "
        f"触发方式={req.trigger_type}"
    )

    if req.review_id:
        existing = execute_query(
            "SELECT record_id FROM procurement_records WHERE review_id = :rid ORDER BY record_id",
            {"rid": req.review_id}
        )
        if existing:
            existing_ids = [row["record_id"] for row in existing if row.get("record_id")]
            first_id = existing_ids[0] if existing_ids else ""
            po_id = "-".join(first_id.split("-")[:2]) if first_id else ""
            logger.info(f"[webhook] 采购记录已存在，跳过重复写入: {req.review_id}, {len(existing_ids)} 条")
            return {
                "code": 200,
                "data": {
                    "review_id": req.review_id,
                    "record_ids": existing_ids,
                    "purchase_order_id": po_id,
                    "total_count": len(existing_ids),
                    "already_created": True,
                    "source": req.source,
                    "written_at": datetime.now().isoformat(),
                }
            }

    record_ids = []
    for i, record in enumerate(req.records):
        rid = f"PR-{datetime.now().strftime('%Y%m%d')}-{i+1:03d}"
        record_ids.append(rid)

        sku = record.get("sku", "")
        sku_name = record.get("sku_name", record.get("name", ""))
        category = record.get("category", "")
        quantity = record.get("quantity", record.get("final_qty", 0))
        unit_cost = float(record.get("unit_cost", 0))
        supplier = record.get("supplier", "")
        warehouse = record.get("warehouse", "")

        execute_insert(
            """INSERT INTO procurement_records
               (record_id, review_id, sku, sku_name, category, quantity, unit_cost, total_cost,
                supplier, warehouse, trigger_type, source, approver)
               VALUES (:record_id, :review_id, :sku, :sku_name, :category, :quantity,
                       :unit_cost, :total_cost, :supplier, :warehouse, :trigger_type, :source, :approver)""",
            {"record_id": rid, "review_id": req.review_id, "sku": sku,
             "sku_name": sku_name, "category": category, "quantity": quantity,
             "unit_cost": unit_cost, "total_cost": round(unit_cost * quantity, 2),
             "supplier": supplier, "warehouse": warehouse,
             "trigger_type": req.trigger_type, "source": req.source,
             "approver": record.get("approver", "")}
        )

        # 更新库存的 in_transit（在途量）
        if quantity > 0:
            execute_insert(
                "UPDATE inventory SET in_transit = in_transit + :qty WHERE sku = :sku",
                {"qty": quantity, "sku": sku}
            )

        logger.info(f"[webhook] 采购记录已写入: {rid} - {sku} x{quantity}")

    # TODO: 同步写入飞书多维表格
    # from procurement_agent.services.feishu_service import feishu_service
    # await feishu_service.write_records(req.records)

    return {
        "code": 200,
        "data": {
            "record_ids": record_ids,
            "total_count": len(record_ids),
            "source": req.source,
            "written_at": datetime.now().isoformat()
        }
    }


@router.post("/notify")
async def send_notification(req: NotifyRequest):
    """
    【n8n 节点：消息推送通知】
    采购记录生成后，推送审批提醒给采购负责人
    
    支持飞书群机器人 Webhook 发送富文本卡片消息，
    包含审批结果、AI 结构化建议、品类分析和明细数据。
    """
    logger.info(
        f"[webhook] 消息推送 — "
        f"接收人={req.recipients}, "
        f"紧急程度={req.urgency}, "
        f"关联记录={len(req.record_ids)}条"
    )

    # 记录通知日志
    execute_insert(
        """INSERT INTO workflow_logs (workflow_run_id, node_name, action, detail)
           VALUES (:run_id, 'notify', 'success', :detail)""",
        {"run_id": req.record_ids[0] if req.record_ids else 'notify',
         "detail": f'{{"recipients":{json.dumps(req.recipients)},"record_ids":{json.dumps(req.record_ids)}}}'}
    )

    # 从请求中提取审核相关信息
    review_id = ""
    status = "approved"
    approver = ""
    items = []
    total_qty = 0
    trigger_type = req.trigger_type
    
    # 尝试从 records 中提取信息
    if req.records:
        items = req.records
        total_qty = sum(r.get("quantity", r.get("final_qty", 0)) for r in req.records)
    
    # 从 review_id 查询完整的审核数据
    if req.review_id:
        review_id = req.review_id
        review_records = execute_query(
            "SELECT * FROM review_records WHERE review_id = :review_id",
            {"review_id": req.review_id}
        )
        if review_records:
            review = review_records[0]
            status = review.get("status", "approved")
            approver = review.get("approver", "")
            trigger_type = review.get("trigger_type", trigger_type)
            
            # 查询明细
            review_items = execute_query(
                "SELECT * FROM review_items WHERE review_id = :review_id ORDER BY id",
                {"review_id": req.review_id}
            )
            if review_items:
                for item in review_items:
                    for k in ("daily_sales_avg",):
                        if k in item and item[k] is not None:
                            item[k] = float(item[k])
                items = review_items
                total_qty = sum(
                    (item.get("human_modified_qty") or item.get("ai_suggested_qty", 0))
                    for item in review_items
                )

    # 发送飞书通知
    feishu_result = await feishu_service.send_procurement_card(
        review_id=review_id,
        status=status,
        approver=approver,
        items=items,
        total_qty=total_qty,
        comment=req.message,
        trigger_type=trigger_type
    )

    return {
        "code": 200,
        "data": {
            "message_id": f"MSG-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "recipients": req.recipients,
            "feishu_result": feishu_result,
            "sent_at": datetime.now().isoformat()
        }
    }

"""
财务工作流回调端点
────────────────────────────────────────
简化后的 n8n 财务工作流只负责：
  1. /receive-procurement  → 接收采购全量数据
  2. /budget-check         → 预算校验 + AI分析
  3. /send-finance-review  → 发送财务复核卡片
财务主管点击卡片后，/feishu/card-callback 直接完成：
  复核通过 → 拨款 → 记账 → 归档并通知
  复核驳回 → 标记驳回并通知
"""
import json
import sys
from pathlib import Path

_project_root = str(Path(__file__).resolve().parent.parent.parent.parent.parent)
from fastapi import APIRouter, Request
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from datetime import datetime
import logging

from finance_agent.core.db import execute_query, execute_insert
from finance_agent.core.config import finance_config

logger = logging.getLogger("finance_webhook")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

router = APIRouter(prefix="/api/v1/finance", tags=["财务工作流回调"])

def _repair_procurement_total_cost(review_id: str, current_total_cost: float = 0.0) -> float:
    """财务收件箱金额为 0 时，从正式采购单明细重算并写回。"""
    current = round(float(current_total_cost or 0), 2)
    if current > 0:
        return current

    records = execute_query(
        """SELECT quantity, unit_cost, total_cost
           FROM procurement_records
           WHERE review_id = :rid ORDER BY id""",
        {"rid": review_id}
    )
    fixed_cost = 0.0
    if records:
        fixed_cost = sum(
            float(record.get("total_cost") or 0)
            for record in records
        )
        if fixed_cost <= 0:
            fixed_cost = sum(
                float(record.get("quantity") or 0)
                * float(record.get("unit_cost") or 0)
                for record in records
            )

    if fixed_cost <= 0:
        item_rows = execute_query(
            """SELECT COALESCE(ri.human_modified_qty, ri.ai_suggested_qty, 0) AS qty,
                      COALESCE(inv.unit_cost, 0) AS unit_cost
               FROM review_items ri
               LEFT JOIN inventory inv ON ri.sku = inv.sku
               WHERE ri.review_id = :rid""",
            {"rid": review_id}
        )
        fixed_cost = sum(
            float(row.get("qty") or 0) * float(row.get("unit_cost") or 0)
            for row in item_rows
        )

    if fixed_cost > 0:
        fixed_cost = round(float(fixed_cost), 2)
        execute_insert(
            """UPDATE finance_procurement_inbox
               SET total_cost = :total_cost
               WHERE review_id = :rid AND total_cost <= 0""",
            {"total_cost": fixed_cost, "rid": review_id}
        )
        logger.info(f"[财务] 已按采购明细补正金额: {review_id} → ¥{fixed_cost:,.2f}")

    return fixed_cost


def _extract_card_action(payload: dict) -> dict:
    action = payload.get("action") or payload.get("event", {}).get("action") or {}
    value = action.get("value") or payload.get("value") or {}
    return value if isinstance(value, dict) else {}


def _extract_operator_open_id(payload: dict) -> str:
    event = payload.get("event") or payload
    operator = payload.get("operator") or event.get("operator") or {}
    if isinstance(operator, dict):
        for key in ("open_id", "union_id", "user_id"):
            if operator.get(key):
                return str(operator[key])
        operator_id = operator.get("operator_id") or {}
        if isinstance(operator_id, dict):
            for key in ("open_id", "union_id", "user_id"):
                if operator_id.get(key):
                    return str(operator_id[key])
    for key in ("open_id", "union_id", "user_id"):
        if payload.get(key):
            return str(payload[key])
    if isinstance(operator, dict):
        return ""
    return str(operator or "")


def _finance_result_card(review_id: str, approved: bool, message: str) -> dict:
    return {
        "config": {"wide_screen_mode": True},
        "header": {
            "template": "green" if approved else "red",
            "title": {"tag": "plain_text", "content": "财务复核已通过" if approved else "财务复核已驳回"},
        },
        "elements": [
            {"tag": "div", "text": {"tag": "lark_md", "content": f"**审核单号：** {review_id}\n{message}"}},
            {
                "tag": "action",
                "actions": [
                    {
                        "tag": "button",
                        "text": {"tag": "plain_text", "content": "✅ 已复核通过" if approved else "复核通过"},
                        "type": "primary" if approved else "default",
                        "disabled": True,
                    },
                    {
                        "tag": "button",
                        "text": {"tag": "plain_text", "content": "已驳回" if not approved else "复核驳回不可用"},
                        "type": "danger" if not approved else "default",
                        "disabled": True,
                    },
                ],
            },
        ],
    }


@router.post("/feishu/card-callback")
async def feishu_card_callback(payload: dict):
    if payload.get("challenge"):
        return {"challenge": payload.get("challenge")}

    logger.info("[财务] 卡片回调payload=%s", json.dumps(payload, ensure_ascii=False, default=str))

    value = _extract_card_action(payload)
    if value.get("action") != "finance_review":
        return {"toast": {"type": "error", "content": "未知财务卡片操作。"}}

    manager_id = finance_config.feishu_finance_manager_id
    operator_id = _extract_operator_open_id(payload)
    if manager_id and (not operator_id or operator_id != manager_id):
        logger.warning(
            f"[财务] 非财务主管点击复核按钮: operator={operator_id or '(missing)'}"
        )
        return {"toast": {"type": "error", "content": "仅财务主管可执行财务复核操作。"}}

    review_id = value.get("review_id", "")
    status = value.get("status", "")
    reviewer = value.get("reviewer", "财务主管")
    if not review_id or status not in ("approved", "rejected"):
        return {"toast": {"type": "error", "content": "财务复核参数缺失。"}}

    result = await finance_review_callback(review_id=review_id, status=status, reviewer=reviewer)
    if isinstance(result, dict) and result.get("code") not in (None, 200):
        return {
            "toast": {
                "type": "error",
                "content": result.get("message", "财务复核处理失败。"),
            }
        }
    message = result.get("message", "财务复核结果已保存") if isinstance(result, dict) else "财务复核结果已保存"
    logger.info("[财务] 卡片回调处理完成: review_id=%s status=%s result=%s", review_id, status, message)
    return {"toast": {"type": "success", "content": "财务复核已处理。"}}
# ──── 请求模型 ────

class ProcurementData(BaseModel):
    """采购审批通过后推送的全量数据"""
    review_id: str
    approver: str
    comment: str = ""
    items: List[Dict[str, Any]]
    total_qty: int
    total_cost: float = 0.0
    budget_check: Optional[Dict] = None
    purchase_order: Optional[Dict] = None
    excel_filename: str = ""
    trigger_type: str = "manual"

class BudgetCheckResult(BaseModel):
    """预算校验结果"""
    review_id: str
    passed: bool
    total_cost: float
    monthly_budget: float
    used_budget: float
    remaining_budget: float
    usage_pct: float
    message: str

class FeishuReviewCallback(BaseModel):
    """财务人员飞书复核回调"""
    review_id: str
    status: str          # "approved" / "rejected"
    reviewer: str
    comment: str = ""

class PaymentRequest(BaseModel):
    """拨款请求"""
    review_id: str
    amount: float
    payment_method: str = "bank_transfer"
    note: str = ""


class LedgerEntry(BaseModel):
    """记账请求"""
    review_id: str
    debit_account: str = "采购支出"
    credit_account: str = "银行存款"
    amount: float
    voucher_no: str = ""


# ──── 端点实现 ────

@router.post("/receive-procurement")
async def receive_procurement(req: ProcurementData):
    """
    【n8n 第1步】接收采购全量数据
    采购审批通过后，POST 到此端点，将采购数据存入财务系统
    """
    logger.info(
        f"[财务] 收到采购数据 → review_id={req.review_id}, "
        f"items={len(req.items)}, total_qty={req.total_qty}"
    )

    purchase_order = req.purchase_order or {}
    budget_check = req.budget_check or {}
    total_cost = float(req.total_cost or 0)
    if total_cost <= 0:
        total_cost = float(purchase_order.get("total_cost", 0) or 0)
    if total_cost <= 0:
        total_cost = sum(
            float(record.get("total_cost", 0) or 0)
            for record in (purchase_order.get("records") or [])
        )
    if total_cost <= 0:
        total_cost = float(budget_check.get("total_cost", 0) or 0)
    if total_cost <= 0:
        for item in req.items:
            qty = item.get("human_modified_qty") or item.get("ai_suggested_qty", 0)
            unit_cost = float(item.get("unit_cost", 0))
            total_cost += qty * unit_cost
    if total_cost <= 0:
        total_cost = _repair_procurement_total_cost(req.review_id, 0.0)

    existing = execute_query(
        "SELECT status, total_cost, purchase_order_id FROM finance_procurement_inbox WHERE review_id = :rid",
        {"rid": req.review_id}
    )
    if existing:
        row = existing[0]
        if total_cost > float(row.get("total_cost") or 0):
            execute_insert(
                "UPDATE finance_procurement_inbox SET total_cost = :total_cost WHERE review_id = :rid",
                {"total_cost": round(total_cost, 2), "rid": req.review_id}
            )
            logger.info(f"[财务] 已补正采购金额: {req.review_id} → ¥{total_cost:,.2f}")
        repaired_cost = _repair_procurement_total_cost(
            req.review_id,
            float(row.get("total_cost") or 0)
        )
        if repaired_cost > total_cost:
            total_cost = repaired_cost
        po_id = purchase_order.get("purchase_order_id", "")
        if po_id and row.get("purchase_order_id") != po_id:
            execute_insert(
                "UPDATE finance_procurement_inbox SET purchase_order_id = :po_id WHERE review_id = :rid",
                {"po_id": po_id, "rid": req.review_id}
            )
        logger.info(f"[财务] 采购数据已接收过，跳过重复写入: {req.review_id}")
        return {
            "code": 200,
            "data": {
                "review_id": req.review_id,
                "status": row.get("status", "received"),
                "total_cost": round(max(total_cost, float(row.get("total_cost") or 0)), 2),
                "already_received": True,
                "message": f"财务系统已接收过采购数据: {req.review_id}"
            }
        }

    # 存入 finance_procurement_inbox 表（财务收件箱）
    execute_insert(
        """INSERT INTO finance_procurement_inbox
           (review_id, approver, comment, total_qty, total_cost,
            item_count, budget_check_passed, purchase_order_id,
            trigger_type, received_at, status)
           VALUES (:review_id, :approver, :comment, :total_qty, :total_cost,
                   :item_count, :budget_passed, :po_id,
                   :trigger_type, :now, 'received')""",
        {
            "review_id": req.review_id,
            "approver": req.approver,
            "comment": req.comment,
            "total_qty": req.total_qty,
            "total_cost": round(total_cost, 2),
            "item_count": len(req.items),
            "budget_passed": budget_check.get("passed", True),
            "po_id": purchase_order.get("purchase_order_id", ""),
            "trigger_type": req.trigger_type,
            "now": datetime.now().isoformat(),
        }
    )
    return {
        "code": 200,
        "data": {
            "review_id": req.review_id,
            "status": "received",
            "total_cost": round(total_cost, 2),
            "message": f"✅ 财务系统已接收采购数据: {req.review_id}"
        }
    }

@router.post("/budget-check")
async def finance_budget_check(request: Request):
    """
    【n8n 第2步】财务预算校验（数值计算 + AI智能分析）
    """
    body = await request.json()
    review_id = body.get("review_id", "")

    logger.info(f"[财务] 预算校验: {review_id}")

    MONTHLY_BUDGET = finance_config.monthly_budget
    # 查询收件箱中的采购数据
    inbox = execute_query(
        "SELECT * FROM finance_procurement_inbox WHERE review_id = :rid",
        {"rid": review_id}
    )
    if not inbox:
        return {"code": 404, "message": f"未找到采购数据: {review_id}"}

    total_cost = float(inbox[0].get("total_cost", 0))
    repaired_cost = _repair_procurement_total_cost(review_id, total_cost)
    if repaired_cost > 0:
        total_cost = repaired_cost
    total_qty = int(inbox[0].get("total_qty", 0))

    # 查询本月已拨款总额
    now = datetime.now()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    existing = execute_query(
        """SELECT COALESCE(SUM(amount), 0) as used
           FROM finance_payments
           WHERE status = 'paid' AND paid_at >= :month_start""",
        {"month_start": month_start.isoformat()}
    )
    used_budget = float(existing[0]["used"]) if existing else 0.0

    remaining = MONTHLY_BUDGET - used_budget
    passed = total_cost <= remaining
    usage_pct = round((used_budget + total_cost) / MONTHLY_BUDGET * 100, 1)

    # 更新收件箱状态
    execute_insert(
        "UPDATE finance_procurement_inbox SET budget_status = :status WHERE review_id = :rid",
        {"status": "passed" if passed else "exceeded", "rid": review_id}
    )

    # 构建数值计算结果
    result = {
        "review_id": review_id,
        "passed": passed,
        "total_cost": round(total_cost, 2),
        "monthly_budget": MONTHLY_BUDGET,
        "used_budget": round(used_budget, 2),
        "remaining_budget": round(remaining, 2),
        "usage_pct": usage_pct,
        "message": (
            f"✅ 预算充足，本次采购 ¥{total_cost:,.2f}；"
            f"月度预算剩余 ¥{remaining:,.2f}（使用{usage_pct}%）"
        ) if passed else (
            f"⚠️ 预算不足！本次 ¥{total_cost:,.2f}；"
            f"仅剩 ¥{remaining:,.2f}，超出 ¥{total_cost - remaining:,.2f}"
        )
    }

    # ──── AI 智能财务分析 ────
    try:
        from finance_agent.services.ai_finance_analyzer import analyze_procurement

        # 从 review_items 表查询采购明细（inbox 表没有 items JSON）
        items = execute_query(
            """SELECT ri.sku, ri.sku_name, ri.category, ri.current_stock,
                      ri.safety_stock, ri.daily_sales_avg, ri.ai_suggested_qty,
                      ri.human_modified_qty, COALESCE(inv.unit_cost, 0) AS unit_cost
               FROM review_items ri
               LEFT JOIN inventory inv ON ri.sku = inv.sku
               WHERE ri.review_id = :rid""",
            {"rid": review_id}
        )
        for item in items:
            for k in ("daily_sales_avg", "unit_cost"):
                if k in item and item[k] is not None:
                    item[k] = float(item[k])

        ai_analysis = analyze_procurement(
            review_id=review_id,
            items=items,
            total_qty=total_qty,
            total_cost=total_cost,
            budget_info=result,
        )
        result["ai_analysis"] = ai_analysis
        logger.info(f"[财务] AI分析完成: risk={ai_analysis.get('risk_level')}")
    except Exception as e:
        logger.error(f"[财务] AI分析失败（不影响主流程）: {e}")
        result["ai_analysis"] = {"risk_level": "unknown", "error": str(e)}

    return {"code": 200, "data": result}


@router.post("/send-finance-review")
async def send_finance_review(request: Request):
    """
    【n8n 第3步】发送财务复核飞书卡片
    预算校验完成后，向财务主管发送包含 AI 分析的复核卡片
    """
    body = await request.json()
    review_id = body.get("review_id", "")

    logger.info(f"[财务] 发送飞书复核卡片: {review_id}")

    # 查询收件箱数据
    inbox = execute_query(
        "SELECT * FROM finance_procurement_inbox WHERE review_id = :rid",
        {"rid": review_id}
    )
    if not inbox:
        return {"code": 404, "message": f"未找到采购数据: {review_id}"}

    row = inbox[0]
    total_cost = float(row.get("total_cost", 0))
    repaired_cost = _repair_procurement_total_cost(review_id, total_cost)
    if repaired_cost > 0:
        total_cost = repaired_cost
    total_qty = int(row.get("total_qty", 0))
    approver = row.get("approver", "")

    # 查询审核明细
    items = execute_query(
        """SELECT ri.sku, ri.sku_name, ri.category, ri.ai_suggested_qty, ri.human_modified_qty,
                  COALESCE(inv.unit_cost, 0) as unit_cost
           FROM review_items ri
           LEFT JOIN inventory inv ON ri.sku = inv.sku
           WHERE ri.review_id = :rid""",
        {"rid": review_id}
    )
    for item in items:
        for k in ("unit_cost",):
            if k in item and item[k] is not None:
                item[k] = float(item[k])

    # 重新运行预算校验 + AI分析（获取完整结果）
    budget_result = body.get("budget_result", {})
    if not budget_result or float((budget_result.get("total_cost") or 0)) <= 0:
        budget_result = {}
    if not budget_result:
        # 如果没有传入，重新运行
        from finance_agent.services.ai_finance_analyzer import analyze_procurement
        MONTHLY_BUDGET = finance_config.monthly_budget
        now = datetime.now()
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        existing = execute_query(
            "SELECT COALESCE(SUM(amount), 0) as used FROM finance_payments WHERE status = 'paid' AND paid_at >= :ms",
            {"ms": month_start.isoformat()}
        )
        used_budget = float(existing[0]["used"]) if existing else 0.0
        remaining = MONTHLY_BUDGET - used_budget
        passed = total_cost <= remaining
        usage_pct = round((used_budget + total_cost) / MONTHLY_BUDGET * 100, 1)
        budget_result = {
            "passed": passed, "total_cost": total_cost,
            "monthly_budget": MONTHLY_BUDGET, "used_budget": used_budget,
            "remaining_budget": remaining, "usage_pct": usage_pct,
            "message": f"预算充足" if passed else f"超出 ¥{total_cost-remaining:,.2f}"
        }

    # 发送飞书卡片
    from finance_agent.services.feishu_finance_service import feishu_finance_service
    feishu_result = await feishu_finance_service.send_finance_review_card(
        review_id=review_id,
        items=items,
        total_cost=total_cost,
        total_qty=total_qty,
        budget_result=budget_result,
        approver=approver,
    )

    # 更新收件箱状态
    execute_insert(
        "UPDATE finance_procurement_inbox SET status = 'reviewing' WHERE review_id = :rid",
        {"rid": review_id}
    )

    logger.info(f"[财务] 飞书卡片已发送: {review_id}, result={feishu_result}")
    return {
        "code": 200,
        "data": {
            "review_id": review_id,
            "feishu_result": feishu_result,
            "status": "reviewing",
            "message": f"✅ 财务复核卡片已发送给财务主管"
        }
    }


@router.get("/finance-review-callback")
async def finance_review_callback(
    review_id: str = "",
    status: str = "",
    reviewer: str = "财务主管",
    reason: str = "",
):
    """
    【财务主管飞书卡片按钮回调】
    财务主管点击"确认拨款"或"驳回"后，飞书打开此URL

    - approved: 自动执行拨款 → 记账 → 归档
    - rejected: 标记驳回，发飞书通知
    """
    logger.info(f"[财务] 审核回调: {review_id}, status={status}, reviewer={reviewer}")

    if not review_id or not status:
        return {
            "code": 400,
            "message": "缺少 review_id 或 status 参数",
            "html": "<h2>❌ 参数缺失</h2><p>需要 review_id 和 status 参数</p>"
        }

    now = datetime.now()

    # 防重复提交：状态机 + 流水/凭证双检查
    existing = execute_query(
        """SELECT status, payment_status, payment_id, voucher_no
           FROM finance_procurement_inbox WHERE review_id = :rid""",
        {"rid": review_id}
    )
    if not existing:
        return {
            "code": 404,
            "message": f"未找到: {review_id}",
            "html": f"<h2>未找到</h2><p>{review_id} 不在财务收件箱中。</p>"
        }

    row = existing[0]
    current_status = row.get("status", "")
    payment_row = execute_query(
        "SELECT payment_id FROM finance_payments WHERE review_id = :rid AND status = 'paid' ORDER BY id LIMIT 1",
        {"rid": review_id}
    )
    ledger_count_row = execute_query(
        "SELECT COUNT(*) AS cnt FROM finance_ledger WHERE review_id = :rid",
        {"rid": review_id}
    )
    ledger_count = int(ledger_count_row[0]["cnt"]) if ledger_count_row else 0
    already_processed = False
    if status == "approved" and (
        current_status in ("approved", "paid", "archived")
        or payment_row
        or ledger_count > 0
    ):
        already_processed = True
    elif status == "rejected" and (
        current_status in ("approved", "rejected", "paid", "archived")
        or payment_row
        or ledger_count > 0
    ):
        already_processed = True

    if already_processed:
        return {
            "code": 200,
            "data": {
                "review_id": review_id,
                "status": current_status,
                "payment_id": row.get("payment_id", ""),
                "voucher_no": row.get("voucher_no", ""),
                "already_processed": True,
            },
            "message": f"⚠️ {review_id} 已处理过（当前状态 {current_status}），无需重复操作",
            "html": f"<h2>⚠️ 已处理</h2><p>{review_id} 已处理，无需重复操作。</p>"
        }

    if status == "approved":
        # ──── 审核通过：自动执行拨款 → 记账 → 归档 ────
        inbox = execute_query(
            "SELECT * FROM finance_procurement_inbox WHERE review_id = :rid",
            {"rid": review_id}
        )
        if not inbox:
            return {"code": 404, "message": f"未找到: {review_id}"}

        total_cost = float(inbox[0].get("total_cost", 0))
        repaired_cost = _repair_procurement_total_cost(review_id, total_cost)
        if repaired_cost > 0:
            total_cost = repaired_cost

        # Step 1: 拨款
        payment_id = f"PAY-{now.strftime('%Y%m%d%H%M%S')}"
        execute_insert(
            """INSERT INTO finance_payments
               (payment_id, review_id, amount, payment_method, status, note, paid_at)
               VALUES (:pid, :rid, :amount, 'bank_transfer', 'paid', :note, :now)""",
            {"pid": payment_id, "rid": review_id, "amount": total_cost,
             "note": f"{reviewer or '财务主管'}复核通过", "now": now.isoformat()}
        )

        # Step 2: 记账（借贷双录）
        voucher_no = f"V-{now.strftime('%Y%m%d')}-{review_id[-6:]}"
        for direction, account in [("debit", "采购支出"), ("credit", "银行存款")]:
            execute_insert(
                """INSERT INTO finance_ledger
                   (voucher_no, review_id, account, direction, amount, entry_type, created_at)
                   VALUES (:vno, :rid, :account, :dir, :amount, 'procurement', :now)""",
                {"vno": voucher_no, "rid": review_id, "account": account,
                 "dir": direction, "amount": total_cost, "now": now.isoformat()}
            )

        # Step 3: 更新收件箱状态为已拨款
        execute_insert(
            """UPDATE finance_procurement_inbox
               SET status = 'paid', payment_status = 'paid', payment_id = :pid,
                   ledger_status = 'recorded', voucher_no = :vno,
                   reviewed_at = :now
               WHERE review_id = :rid""",
            {"pid": payment_id, "vno": voucher_no, "now": now.isoformat(), "rid": review_id}
        )

        # Step 4: 自动归档
        execute_insert(
            "UPDATE finance_procurement_inbox SET status = 'archived', archived_at = :now WHERE review_id = :rid",
            {"now": now.isoformat(), "rid": review_id}
        )

        # Step 5: 发送拨款完成飞书通知
        try:
            from finance_agent.services.feishu_finance_service import feishu_finance_service
            await feishu_finance_service.send_payment_complete_card(
                review_id=review_id, payment_id=payment_id, amount=total_cost
            )
        except Exception as e:
            logger.error(f"[财务] 拨款完成通知发送失败: {e}")

        logger.info(f"[财务] 财务复核通过 → 拨款+记账+归档完成: {review_id}")
        return {
            "code": 200,
            "data": {
                "review_id": review_id,
                "payment_id": payment_id,
                "voucher_no": voucher_no,
                "amount": total_cost,
                "status": "paid_and_archived"
            },
            "message": f"✅ 财务复核通过！拨款 {payment_id} ¥{total_cost:,.2f} 已完成"
        }

    elif status == "rejected":
        # ──── 审核驳回 ────
        execute_insert(
            """UPDATE finance_procurement_inbox
               SET status = 'rejected', reviewed_at = :now
               WHERE review_id = :rid""",
            {"now": now.isoformat(), "rid": review_id}
        )

        # 发送驳回通知
        try:
            from finance_agent.services.feishu_finance_service import feishu_finance_service
            await feishu_finance_service.send_reject_notify_card(
                review_id=review_id, reviewer=reviewer, reason=reason
            )
        except Exception as e:
            logger.error(f"[财务] 驳回通知发送失败: {e}")

        logger.info(f"[财务] 已驳回: {review_id}")
        return {
            "code": 200,
            "data": {"review_id": review_id, "status": "rejected"},
            "message": f"❌ 已驳回采购单 {review_id}"
        }

    else:
        return {"code": 400, "message": f"无效状态: {status}"}


@router.post("/payment")
async def process_payment(req: PaymentRequest):
    """
    【n8n 第4步】拨款处理
    财务复核通过后，执行拨款（记录拨款流水）
    """
    logger.info(f"[财务] 拨款处理 → review_id={req.review_id}, amount=¥{req.amount:,.2f}")

    existing_payment = execute_query(
        """SELECT payment_id, amount FROM finance_payments
           WHERE review_id = :rid AND status = 'paid' ORDER BY id LIMIT 1""",
        {"rid": req.review_id}
    )
    if existing_payment:
        row = existing_payment[0]
        payment_id = row.get("payment_id", "")
        execute_insert(
            """UPDATE finance_procurement_inbox
               SET payment_status = 'paid', payment_id = :pid
               WHERE review_id = :rid AND (payment_id IS NULL OR payment_id = '')""",
            {"pid": payment_id, "rid": req.review_id}
        )
        logger.info(f"[财务] 拨款已存在，跳过重复拨款: {req.review_id}, {payment_id}")
        return {
            "code": 200,
            "data": {
                "payment_id": payment_id,
                "review_id": req.review_id,
                "amount": float(row.get("amount") or 0),
                "status": "paid",
                "already_created": True,
                "message": f"✅ 该采购单已有拨款: {payment_id}"
            }
        }

    now = datetime.now()
    payment_id = f"PAY-{now.strftime('%Y%m%d%H%M%S')}"

    execute_insert(
        """INSERT INTO finance_payments
           (payment_id, review_id, amount, payment_method,
            status, note, paid_at)
           VALUES (:pid, :rid, :amount, :method,
                   'paid', :note, :now)""",
        {
            "pid": payment_id,
            "rid": req.review_id,
            "amount": req.amount,
            "method": req.payment_method,
            "note": req.note,
            "now": now.isoformat(),
        }
    )

    # 更新收件箱
    execute_insert(
        "UPDATE finance_procurement_inbox SET payment_status = 'paid', payment_id = :pid WHERE review_id = :rid",
        {"pid": payment_id, "rid": req.review_id}
    )

    result = {
        "payment_id": payment_id,
        "review_id": req.review_id,
        "amount": req.amount,
        "status": "paid",
        "paid_at": now.isoformat(),
        "message": f"✅ 拨款成功: {payment_id}, ¥{req.amount:,.2f}"
    }

    logger.info(f"[财务] 拨款完成: {payment_id}")
    return {"code": 200, "data": result}

@router.post("/ledger")
async def create_ledger_entry(req: LedgerEntry):
    """
    【n8n 第5步】记账
    拨款完成后，生成会计凭证
    """
    logger.info(f"[财务] 记账 → review_id={req.review_id}, amount=¥{req.amount:,.2f}")

    existing_ledger = execute_query(
        "SELECT voucher_no, direction FROM finance_ledger WHERE review_id = :rid ORDER BY id",
        {"rid": req.review_id}
    )
    if existing_ledger:
        existing_vno = existing_ledger[0].get("voucher_no", "")
        existing_dirs = {row.get("direction") for row in existing_ledger}
        missing_entries = [
            (direction, account)
            for direction, account in [("debit", req.debit_account), ("credit", req.credit_account)]
            if direction not in existing_dirs
        ]
        for direction, account in missing_entries:
            execute_insert(
                """INSERT INTO finance_ledger
                   (voucher_no, review_id, account, direction, amount, entry_type, created_at)
                   VALUES (:vno, :rid, :account, :dir, :amount, 'procurement', :now)""",
                {"vno": existing_vno, "rid": req.review_id, "account": account,
                 "dir": direction, "amount": req.amount, "now": datetime.now().isoformat()}
            )
        execute_insert(
            "UPDATE finance_procurement_inbox SET ledger_status = 'recorded', voucher_no = :vno WHERE review_id = :rid",
            {"vno": existing_vno, "rid": req.review_id}
        )
        logger.info(f"[财务] 记账已存在或已补齐: {req.review_id}, {existing_vno}")
        return {
            "code": 200,
            "data": {
                "voucher_no": existing_vno,
                "review_id": req.review_id,
                "debit": {"account": req.debit_account, "amount": req.amount},
                "credit": {"account": req.credit_account, "amount": req.amount},
                "already_created": True,
                "message": f"✅ 该采购单已有凭证: {existing_vno}"
            }
        }

    now = datetime.now()
    voucher_no = req.voucher_no or f"V-{now.strftime('%Y%m%d')}-{req.review_id[-6:]}"

    # 借方
    execute_insert(
        """INSERT INTO finance_ledger
           (voucher_no, review_id, account, direction, amount, entry_type, created_at)
           VALUES (:vno, :rid, :account, 'debit', :amount, 'procurement', :now)""",
        {"vno": voucher_no, "rid": req.review_id, "account": req.debit_account,
         "amount": req.amount, "now": now.isoformat()}
    )

    # 贷方
    execute_insert(
        """INSERT INTO finance_ledger
           (voucher_no, review_id, account, direction, amount, entry_type, created_at)
           VALUES (:vno, :rid, :account, 'credit', :amount, 'procurement', :now)""",
        {"vno": voucher_no, "rid": req.review_id, "account": req.credit_account,
         "amount": req.amount, "now": now.isoformat()}
    )

    # 更新收件箱
    execute_insert(
        "UPDATE finance_procurement_inbox SET ledger_status = 'recorded', voucher_no = :vno WHERE review_id = :rid",
        {"vno": voucher_no, "rid": req.review_id}
    )

    result = {
        "voucher_no": voucher_no,
        "review_id": req.review_id,
        "debit": {"account": req.debit_account, "amount": req.amount},
        "credit": {"account": req.credit_account, "amount": req.amount},
        "message": f"✅ 记账完成: 凭证 {voucher_no}"
    }

    logger.info(f"[财务] 记账完成: {voucher_no}")
    return {"code": 200, "data": result}
@router.post("/archive")
async def archive_procurement(request: Request):
    """
    【n8n 第6步】归档
    记账完成后，标记归档，流程结束
    """
    body = await request.json()
    review_id = body.get("review_id", "")

    logger.info(f"[财务] 归档 → review_id={review_id}")

    now = datetime.now()
    existing = execute_query(
        "SELECT status, archived_at FROM finance_procurement_inbox WHERE review_id = :rid",
        {"rid": review_id}
    )
    if not existing:
        return {"code": 404, "message": f"未找到采购数据: {review_id}"}
    if existing[0].get("status") == "archived":
        archived_at = existing[0].get("archived_at")
        return {
            "code": 200,
            "data": {
                "review_id": review_id,
                "status": "archived",
                "archived_at": archived_at.isoformat() if hasattr(archived_at, "isoformat") else str(archived_at or ""),
                "already_archived": True,
                "message": f"采购单 {review_id} 已归档，无需重复操作"
            }
        }
    execute_insert(
        """UPDATE finance_procurement_inbox
           SET status = 'archived', archived_at = :now
           WHERE review_id = :rid""",
        {"now": now.isoformat(), "rid": review_id}
    )

    return {
        "code": 200,
        "data": {
            "review_id": review_id,
            "status": "archived",
            "archived_at": now.isoformat(),
            "message": f"✅ 采购单 {review_id} 已归档"
        }
    }


# ──── 查询接口 ────

@router.get("/inbox")
async def list_inbox(status: str = "", limit: int = 50):
    """查询财务收件箱"""
    conditions = []
    params = {}
    if status:
        conditions.append("status = :status")
        params["status"] = status

    where = " AND ".join(conditions) if conditions else "1=1"
    rows = execute_query(
        f"""SELECT * FROM finance_procurement_inbox
            WHERE {where}
            ORDER BY received_at DESC LIMIT :limit""",
        {**params, "limit": limit}
    )
    for r in rows:
        for k in ("received_at", "reviewed_at", "archived_at"):
            if k in r and r[k] and hasattr(r[k], "isoformat"):
                r[k] = r[k].isoformat()
        for k in ("total_cost",):
            if k in r and r[k] is not None:
                r[k] = float(r[k])

    return {"code": 200, "data": rows, "total": len(rows)}


@router.get("/payments")
async def list_payments(review_id: str = "", limit: int = 50):
    """查询拨款记录"""
    conditions = []
    params = {}
    if review_id:
        conditions.append("review_id = :rid")
        params["rid"] = review_id

    where = " AND ".join(conditions) if conditions else "1=1"
    rows = execute_query(
        f"SELECT * FROM finance_payments WHERE {where} ORDER BY paid_at DESC LIMIT :limit",
        {**params, "limit": limit}
    )
    for r in rows:
        for k in ("paid_at",):
            if k in r and r[k] and hasattr(r[k], "isoformat"):
                r[k] = r[k].isoformat()
        for k in ("amount",):
            if k in r and r[k] is not None:
                r[k] = float(r[k])

    return {"code": 200, "data": rows, "total": len(rows)}


@router.get("/ledger")
async def list_ledger(review_id: str = "", voucher_no: str = "", limit: int = 100):
    """查询记账流水"""
    conditions = []
    params = {}
    if review_id:
        conditions.append("review_id = :rid")
        params["rid"] = review_id
    if voucher_no:
        conditions.append("voucher_no = :vno")
        params["vno"] = voucher_no

    where = " AND ".join(conditions) if conditions else "1=1"
    rows = execute_query(
        f"SELECT * FROM finance_ledger WHERE {where} ORDER BY created_at DESC LIMIT :limit",
        {**params, "limit": limit}
    )
    for r in rows:
        for k in ("created_at",):
            if k in r and r[k] and hasattr(r[k], "isoformat"):
                r[k] = r[k].isoformat()
        for k in ("amount",):
            if k in r and r[k] is not None:
                r[k] = float(r[k])

    return {"code": 200, "data": rows, "total": len(rows)}

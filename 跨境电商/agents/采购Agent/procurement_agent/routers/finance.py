"""
财务模块 API 路由
──────────────────────────────────────────
采购审核通过后的财务预算校验 + 正式采购单生成。

业务流程：
  审核通过 → 预算校验 → 生成正式采购单 → 同步采购记录表
"""

import sys
from pathlib import Path

_project_root = str(Path(__file__).resolve().parent.parent.parent.parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from fastapi import APIRouter
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from datetime import datetime
import logging

from procurement_agent.core.db import execute_query, execute_insert

logger = logging.getLogger("finance_router")

router = APIRouter(prefix="/api/v1/procurement/finance", tags=["财务模块"])


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  请求模型
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class BudgetCheckRequest(BaseModel):
    """预算校验请求"""
    review_id: str
    items: List[Dict[str, Any]]
    total_qty: int
    total_cost: float = 0.0


class CreatePurchaseOrderRequest(BaseModel):
    """生成正式采购单请求"""
    review_id: str
    approver: str
    items: List[Dict[str, Any]]
    total_qty: int
    budget_check_passed: bool = True
    comment: str = ""


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  工具函数
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _enrich_items_with_inventory(items: List[Dict]) -> List[Dict]:
    """为审核明细补充库存表中的 unit_cost / supplier / warehouse"""
    sku_list = [item.get("sku", "") for item in items if item.get("sku")]
    if not sku_list:
        return items

    placeholders = ", ".join(f":sku_{i}" for i in range(len(sku_list)))
    params = {f"sku_{i}": sku for i, sku in enumerate(sku_list)}
    inv_rows = execute_query(
        f"""SELECT sku, unit_cost, supplier, warehouse
            FROM inventory WHERE sku IN ({placeholders})""",
        params
    )
    inv_map = {r["sku"]: r for r in inv_rows}

    enriched = []
    for item in items:
        sku = item.get("sku", "")
        inv = inv_map.get(sku, {})
        enriched.append({
            **item,
            "unit_cost": item.get("unit_cost") or float(inv.get("unit_cost", 0)),
            "supplier": item.get("supplier") or inv.get("supplier", ""),
            "warehouse": item.get("warehouse") or inv.get("warehouse", ""),
        })
    return enriched


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  预算校验
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.post("/budget-check")
async def budget_check(req: BudgetCheckRequest):
    """
    财务预算校验
    
    校验逻辑：
    1. 计算本次采购总成本（数量 × 单价）
    2. 查询当月已采购总额
    3. 对比月度预算额度（默认 50 万）
    4. 返回校验结果
    """
    MONTHLY_BUDGET = 500000.0  # 月度预算额度

    # 补充库存表中的单价/供应商/仓库
    items = _enrich_items_with_inventory(req.items)

    # 计算本次采购成本
    total_cost = 0.0
    for item in items:
        qty = item.get("human_modified_qty") or item.get("ai_suggested_qty", 0)
        unit_cost = float(item.get("unit_cost", 0))
        total_cost += qty * unit_cost

    # 查询本月已采购总额
    now = datetime.now()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    
    existing = execute_query(
        """SELECT COALESCE(SUM(total_cost), 0) as used_budget 
           FROM procurement_records 
           WHERE created_at >= :month_start""",
        {"month_start": month_start.isoformat()}
    )
    used_budget = float(existing[0]["used_budget"]) if existing else 0.0

    # 预算判断
    remaining = MONTHLY_BUDGET - used_budget
    passed = total_cost <= remaining
    usage_pct = round((used_budget + total_cost) / MONTHLY_BUDGET * 100, 1)

    result = {
        "review_id": req.review_id,
        "passed": passed,
        "total_cost": round(total_cost, 2),
        "monthly_budget": MONTHLY_BUDGET,
        "used_budget": round(used_budget, 2),
        "remaining_budget": round(remaining, 2),
        "usage_pct": usage_pct,
        "message": (
            f"✅ 预算充足，本次采购 ¥{total_cost:,.2f}，"
            f"月度预算剩余 ¥{remaining:,.2f}（使用 {usage_pct}%）"
        ) if passed else (
            f"⚠️ 预算不足！本次 ¥{total_cost:,.2f}，"
            f"仅剩 ¥{remaining:,.2f}，超出 ¥{total_cost - remaining:,.2f}"
        )
    }

    logger.info(f"[财务] 预算校验: {req.review_id}, passed={passed}, cost=¥{total_cost:,.2f}")
    return {"code": 200, "data": result}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  生成正式采购单
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.post("/create-purchase-order")
async def create_purchase_order(req: CreatePurchaseOrderRequest):
    """
    审核通过后生成正式采购单
    
    1. 将审核明细写入 procurement_records 表
    2. 更新 review_records 状态为「待下单采购」
    3. 返回采购单号列表
    """
    existing = execute_query(
        "SELECT record_id FROM procurement_records WHERE review_id = :rid ORDER BY record_id",
        {"rid": req.review_id}
    )
    if existing:
        existing_ids = [row["record_id"] for row in existing if row.get("record_id")]
        first_id = existing_ids[0] if existing_ids else ""
        po_id = "-".join(first_id.split("-")[:2]) if first_id else ""
        records = execute_query(
            """SELECT record_id, sku, sku_name, category, quantity, unit_cost,
                      total_cost, supplier, warehouse
               FROM procurement_records WHERE review_id = :rid ORDER BY record_id""",
            {"rid": req.review_id}
        )
        for row in records:
            for k in ("unit_cost", "total_cost"):
                if k in row and row[k] is not None:
                    row[k] = float(row[k])
        total_qty = sum(int(row.get("quantity") or 0) for row in records)
        total_cost = sum(float(row.get("total_cost") or 0) for row in records)
        logger.info(
            f"[财务] 采购单已存在，返回已有结果: {req.review_id}, "
            f"PO={po_id}, 共 {len(records)} 条"
        )
        return {
            "code": 200,
            "data": {
                "purchase_order_id": po_id,
                "review_id": req.review_id,
                "records_count": len(records),
                "total_qty": total_qty,
                "total_cost": round(total_cost, 2),
                "status": "审批通过 - 待下单采购",
                "records": records,
                "already_created": True,
                "message": "该审核单已生成过采购单，返回已有结果"
            }
        }

    now = datetime.now()
    po_prefix = f"PO-{now.strftime('%Y%m%d%H%M%S')}"
    records_created = []

    # 补充库存表中的单价/供应商/仓库
    items = _enrich_items_with_inventory(req.items)

    for idx, item in enumerate(items, 1):
        record_id = f"{po_prefix}-{idx:03d}"
        sku = item.get("sku", "")
        sku_name = item.get("sku_name", "")
        category = item.get("category", "")
        qty = item.get("human_modified_qty") or item.get("ai_suggested_qty", 0)
        unit_cost = float(item.get("unit_cost", 0))
        total_cost = round(qty * unit_cost, 2)
        supplier = item.get("supplier", "")
        warehouse = item.get("warehouse", "")

        execute_insert(
            """INSERT INTO procurement_records 
               (record_id, review_id, sku, sku_name, category, quantity, 
                unit_cost, total_cost, supplier, warehouse, trigger_type,
                approval_status, approver, feishu_synced)
               VALUES (:record_id, :review_id, :sku, :sku_name, :category, :qty,
                       :unit_cost, :total_cost, :supplier, :warehouse, 'manual',
                       'approved', :approver, 1)""",
            {
                "record_id": record_id,
                "review_id": req.review_id,
                "sku": sku,
                "sku_name": sku_name,
                "category": category,
                "qty": qty,
                "unit_cost": unit_cost,
                "total_cost": total_cost,
                "supplier": supplier,
                "warehouse": warehouse,
                "approver": req.approver
            }
        )
        records_created.append({
            "record_id": record_id,
            "sku": sku,
            "sku_name": sku_name,
            "quantity": qty,
            "total_cost": total_cost
        })

    # 更新审核主表状态 → 待下单采购
    execute_insert(
        """UPDATE review_records SET status='approved', total_final_qty=:total_qty
           WHERE review_id=:review_id""",
        {"review_id": req.review_id, "total_qty": req.total_qty}
    )

    total_cost = sum(r["total_cost"] for r in records_created)

    result = {
        "purchase_order_id": po_prefix,
        "review_id": req.review_id,
        "records_count": len(records_created),
        "total_qty": req.total_qty,
        "total_cost": round(total_cost, 2),
        "status": "审批通过 - 待下单采购",
        "records": records_created,
        "created_at": now.isoformat()
    }

    logger.info(
        f"[财务] 采购单已生成: {po_prefix}, "
        f"共 {len(records_created)} 条, 总额 ¥{total_cost:,.2f}"
    )
    return {"code": 200, "data": result}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  采购记录查询（含归档）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.get("/records")
async def list_procurement_records(
    status: str = "",
    review_id: str = "",
    limit: int = 50
):
    """查询采购记录（含归档状态）"""
    conditions = []
    params = {}

    if status:
        conditions.append("approval_status = :status")
        params["status"] = status
    if review_id:
        conditions.append("review_id = :review_id")
        params["review_id"] = review_id

    where = " AND ".join(conditions) if conditions else "1=1"
    
    records = execute_query(
        f"""SELECT record_id, review_id, sku, sku_name, category, quantity,
                   unit_cost, total_cost, supplier, warehouse, 
                   approval_status, approver, feishu_synced,
                   created_at, updated_at
            FROM procurement_records
            WHERE {where}
            ORDER BY created_at DESC
            LIMIT :limit""",
        {**params, "limit": limit}
    )

    # 转换 datetime
    for r in records:
        for k in ("created_at", "updated_at"):
            if k in r and r[k]:
                r[k] = r[k].isoformat() if hasattr(r[k], "isoformat") else str(r[k])
        for k in ("unit_cost", "total_cost"):
            if k in r and r[k] is not None:
                r[k] = float(r[k])

    return {"code": 200, "data": records, "total": len(records)}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Excel 导出下载
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.get("/export/{filename}")
async def download_excel(filename: str):
    """下载导出的 Excel 文件"""
    from procurement_agent.services.excel_service import excel_service
    filepath = excel_service.get_file_path(filename)
    if not filepath:
        return {"code": 404, "msg": "文件不存在"}
    
    return FileResponse(
        path=str(filepath),
        filename=filename,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

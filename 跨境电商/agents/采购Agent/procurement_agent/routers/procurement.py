"""
采购订单 API 路由
──────────────────────────────────────────
提供采购订单的 CRUD、批量操作、统计分析接口
"""

from typing import Optional, List, Dict
from fastapi import APIRouter, Header, Body
from procurement_agent.services.procurement_service import (
    create_order, list_orders, get_order, update_order_status, delete_order,
    batch_update_status, batch_create_orders, get_order_statistics,
    get_pending_approval_count, get_recent_orders
)
from procurement_agent.services.cost_analysis import (
    analyze_cost_trend, analyze_price_volatility, suggest_cost_optimization
)
from procurement_agent.core.models import ProcurementOrderCreate

router = APIRouter()


def _get_user(authorization: Optional[str] = Header(None)) -> dict:
    """从请求头解析用户信息（简化版，正式开发接入 JWT 鉴权）"""
    return {"user_id": "procurement", "role": "采购专员"}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  订单 CRUD
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.post("/orders")
async def api_create_order(order_data: ProcurementOrderCreate, authorization: Optional[str] = Header(None)):
    """创建采购订单"""
    user = _get_user(authorization)
    ok, msg, data = create_order(order_data, created_by=user.get("user_id", ""))
    return {"code": 200 if ok else 400, "msg": msg, "data": data}


@router.get("/orders")
async def api_list_orders(status: str = "", supplier: str = "", limit: int = 100):
    """查询订单列表（支持按状态/供应商过滤）"""
    orders = list_orders(status_filter=status, supplier_filter=supplier, limit=limit)
    return {"code": 200, "data": orders, "total": len(orders)}


@router.get("/orders/{order_id}")
async def api_get_order(order_id: str):
    """获取单个订单详情"""
    order = get_order(order_id)
    if order:
        return {"code": 200, "data": order}
    return {"code": 404, "msg": "订单不存在"}


@router.put("/orders/{order_id}/status")
async def api_update_order_status(order_id: str, status: str = "", authorization: Optional[str] = Header(None)):
    """更新订单状态（含状态流转校验）"""
    user = _get_user(authorization)
    ok, msg = update_order_status(order_id, status, operator=user.get("user_id", ""))
    return {"code": 200 if ok else 400, "msg": msg}


@router.delete("/orders/{order_id}")
async def api_delete_order(order_id: str):
    """删除订单（仅允许删除草稿/已取消状态）"""
    ok, msg = delete_order(order_id)
    return {"code": 200 if ok else 400, "msg": msg}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  批量操作
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.post("/orders/batch-status")
async def api_batch_update_status(
    order_ids: List[str] = Body(...),
    status: str = Body(...),
    authorization: Optional[str] = Header(None)
):
    """批量更新订单状态（审批通过/拒绝时批量操作）"""
    user = _get_user(authorization)
    result = batch_update_status(order_ids, status, operator=user.get("user_id", ""))
    return {"code": 200, "data": result}


@router.post("/orders/batch-create")
async def api_batch_create_orders(order_list: List[Dict] = Body(...)):
    """批量创建采购订单（由 n8n 工作流审批通过后调用）"""
    orders = batch_create_orders(order_list, created_by="workflow")
    return {"code": 200, "data": orders, "total": len(orders)}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  统计分析
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.get("/statistics/overview")
async def api_order_statistics(days: int = 30):
    """获取采购订单统计概览（首页看板/报表用）"""
    stats = get_order_statistics(days=days)
    return {"code": 200, "data": stats}


@router.get("/statistics/pending-count")
async def api_pending_count():
    """获取待审批订单数量（首页待办用）"""
    count = get_pending_approval_count()
    return {"code": 200, "data": {"count": count}}


@router.get("/statistics/recent")
async def api_recent_orders(days: int = 7, limit: int = 10):
    """获取最近订单（首页展示用）"""
    orders = get_recent_orders(days=days, limit=limit)
    return {"code": 200, "data": orders}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  成本分析
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.get("/cost/trend/{sku}")
async def api_cost_trend(sku: str, days: int = 30):
    """分析指定 SKU 的采购成本趋势"""
    result = analyze_cost_trend(sku, days=days)
    return {"code": 200, "data": result}


@router.get("/cost/volatility/{sku}")
async def api_price_volatility(sku: str, days: int = 90):
    """分析指定 SKU 的价格波动"""
    result = analyze_price_volatility(sku, days=days)
    return {"code": 200, "data": result}


@router.get("/cost/optimization")
async def api_cost_optimization(top_n: int = 10):
    """生成全局成本优化建议"""
    suggestions = suggest_cost_optimization(top_n=top_n)
    return {"code": 200, "data": suggestions, "total": len(suggestions)}

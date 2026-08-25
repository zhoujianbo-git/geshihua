"""
采购订单服务 — JSON 文件存储
──────────────────────────────────────────
职责：
  1. 采购订单 CRUD（创建/查询/更新/删除）
  2. 订单统计分析（按供应商/状态/时间段）
  3. 批量操作（批量审批、批量下单）
  4. 与工作流生成的采购记录联动

数据存储：data/orders.json（轻量级 JSON 文件，后续可替换为 MySQL）
"""

import json
import time
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from collections import defaultdict

from procurement_agent.core.config import ORDERS_FILE
from procurement_agent.core.models import ProcurementOrderCreate, ProcurementOrder

logger = logging.getLogger("procurement_service")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  文件存储基础操作
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _init_file():
    """初始化 JSON 存储文件，不存在则创建空数组"""
    if not ORDERS_FILE.exists():
        ORDERS_FILE.write_text("[]", encoding="utf-8")


def _load() -> List[Dict]:
    """从 JSON 文件加载全部订单数据"""
    try:
        return json.loads(ORDERS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save(data: List[Dict]):
    """将订单数据持久化到 JSON 文件"""
    ORDERS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


_init_file()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  订单 CRUD
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def create_order(order_data: ProcurementOrderCreate, created_by: str = "") -> Tuple[bool, str, Optional[Dict]]:
    """
    创建采购订单

    流程：
      1. 生成唯一订单号（PO_日期_序号）
      2. 计算订单总金额 = 各明细行 quantity × unit_price 之和
      3. 初始状态为 draft（草稿），需后续审批确认
      4. 追加到 JSON 文件

    :param order_data: 订单创建请求（供应商、明细行、备注）
    :param created_by: 创建人标识
    :return: (是否成功, 消息, 订单数据)
    """
    orders = _load()

    # 生成订单号：PO_20260711_0001
    order_id = f"PO_{datetime.now().strftime('%Y%m%d')}_{int(time.time()) % 10000:04d}"
    total = sum(item.quantity * item.unit_price for item in order_data.items)

    order = {
        "order_id": order_id,
        "supplier": order_data.supplier,
        "items": [item.model_dump() for item in order_data.items],
        "total_amount": round(total, 2),
        "status": "draft",                # draft → pending → approved → ordered → received
        "remark": order_data.remark,
        "created_by": created_by,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat()
    }

    orders.append(order)
    _save(orders)
    logger.info(f"采购订单已创建: {order_id}, 供应商={order_data.supplier}, 金额=¥{total:.2f}")
    return True, "订单创建成功", order


def list_orders(status_filter: str = "", supplier_filter: str = "", limit: int = 100) -> List[Dict]:
    """
    查询订单列表（支持按状态/供应商过滤）

    :param status_filter: 按状态过滤（draft/pending/approved/ordered/received/cancelled）
    :param supplier_filter: 按供应商名称过滤
    :param limit: 返回数量上限
    :return: 按创建时间倒序排列的订单列表
    """
    orders = _load()

    if status_filter:
        orders = [o for o in orders if o["status"] == status_filter]
    if supplier_filter:
        orders = [o for o in orders if o.get("supplier", "") == supplier_filter]

    # 按创建时间倒序
    orders = sorted(orders, key=lambda o: o.get("created_at", ""), reverse=True)
    return orders[:limit]


def get_order(order_id: str) -> Optional[Dict]:
    """
    根据订单号获取单个订单详情

    :param order_id: 订单号（如 PO_20260711_0001）
    :return: 订单字典，不存在返回 None
    """
    orders = _load()
    return next((o for o in orders if o["order_id"] == order_id), None)


def update_order_status(order_id: str, status: str, operator: str = "") -> Tuple[bool, str]:
    """
    更新订单状态

    状态流转规则：
      draft → pending（提交审批）
      pending → approved（审批通过）/ cancelled（取消）
      approved → ordered（已下单给供应商）
      ordered → received（已收货入库）

    :param order_id: 订单号
    :param status: 目标状态
    :param operator: 操作人
    :return: (是否成功, 消息)
    """
    # 合法状态流转映射
    valid_transitions = {
        "draft": ["pending", "cancelled"],
        "pending": ["approved", "cancelled"],
        "approved": ["ordered", "cancelled"],
        "ordered": ["received"],
        "received": [],
        "cancelled": [],
    }

    orders = _load()
    for o in orders:
        if o["order_id"] == order_id:
            current = o["status"]
            allowed = valid_transitions.get(current, [])

            if status not in allowed and status != current:
                return False, f"状态流转不合法: {current} → {status}，允许: {allowed}"

            o["status"] = status
            o["updated_at"] = datetime.now().isoformat()

            # 记录操作日志
            if "logs" not in o:
                o["logs"] = []
            o["logs"].append({
                "action": f"status_{status}",
                "operator": operator,
                "time": datetime.now().isoformat(),
                "from": current,
                "to": status
            })

            _save(orders)
            logger.info(f"订单状态更新: {order_id} {current} → {status} (操作人: {operator})")
            return True, "状态已更新"

    return False, "订单不存在"


def delete_order(order_id: str) -> Tuple[bool, str]:
    """
    删除订单（仅允许删除草稿状态）

    :param order_id: 订单号
    :return: (是否成功, 消息)
    """
    orders = _load()
    target = next((o for o in orders if o["order_id"] == order_id), None)

    if not target:
        return False, "订单不存在"
    if target["status"] not in ("draft", "cancelled"):
        return False, f"仅可删除草稿/已取消订单，当前状态: {target['status']}"

    orders = [o for o in orders if o["order_id"] != order_id]
    _save(orders)
    logger.info(f"订单已删除: {order_id}")
    return True, "订单已删除"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  批量操作
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def batch_update_status(order_ids: List[str], status: str, operator: str = "") -> Dict:
    """
    批量更新订单状态

    用于工作流审批通过后，批量将多个订单从 pending → approved

    :param order_ids: 订单号列表
    :param status: 目标状态
    :param operator: 操作人
    :return: { success: [...], failed: [{order_id, reason}] }
    """
    results = {"success": [], "failed": []}

    for oid in order_ids:
        ok, msg = update_order_status(oid, status, operator)
        if ok:
            results["success"].append(oid)
        else:
            results["failed"].append({"order_id": oid, "reason": msg})

    logger.info(f"批量状态更新完成: 成功={len(results['success'])}条, 失败={len(results['failed'])}条")
    return results


def batch_create_orders(order_list: List[Dict], created_by: str = "workflow") -> List[Dict]:
    """
    批量创建采购订单（由工作流自动触发）

    当 n8n 工作流审批通过后，将 AI 建议的采购数据批量生成正式订单

    :param order_list: 订单数据列表，每项包含 {supplier, sku, name, quantity, unit_price}
    :param created_by: 创建人标识，工作流创建默认为 "workflow"
    :return: 创建成功的订单列表
    """
    created_orders = []

    # 按供应商分组，同一供应商的 SKU 合并为一张订单
    by_supplier = defaultdict(list)
    for item in order_list:
        supplier = item.get("supplier", "默认供应商")
        by_supplier[supplier].append(item)

    for supplier, items in by_supplier.items():
        # 构造 ProcurementOrderCreate
        from procurement_agent.core.models import ProcurementOrderItem
        order_items = [
            ProcurementOrderItem(
                sku=item.get("sku", ""),
                name=item.get("name", ""),
                quantity=item.get("quantity", 0),
                unit_price=item.get("unit_price", 0.0)
            )
            for item in items
        ]

        order_data = ProcurementOrderCreate(
            supplier=supplier,
            items=order_items,
            remark="工作流自动生成"
        )

        ok, msg, order = create_order(order_data, created_by=created_by)
        if ok and order:
            # 工作流创建的订单直接标记为 approved
            update_order_status(order["order_id"], "pending", operator="workflow")
            update_order_status(order["order_id"], "approved", operator="workflow")
            created_orders.append(order)

    logger.info(f"批量创建订单完成: 共{len(created_orders)}张订单")
    return created_orders


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  统计分析
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def get_order_statistics(days: int = 30) -> Dict:
    """
    获取采购订单统计数据

    统计维度：
      - 订单总数、总金额
      - 各状态订单数量
      - 按供应商统计采购金额 TOP5
      - 按品类统计采购数量

    :param days: 统计最近 N 天的数据
    :return: 统计报告字典
    """
    orders = _load()
    cutoff = (datetime.now() - timedelta(days=days)).isoformat()

    # 过滤时间范围内的订单
    recent = [o for o in orders if o.get("created_at", "") >= cutoff]

    # 基础统计
    total_count = len(recent)
    total_amount = sum(o.get("total_amount", 0) for o in recent)

    # 按状态分组
    by_status = defaultdict(int)
    for o in recent:
        by_status[o.get("status", "unknown")] += 1

    # 按供应商统计金额 TOP5
    by_supplier = defaultdict(float)
    for o in recent:
        by_supplier[o.get("supplier", "未知")] += o.get("total_amount", 0)
    top_suppliers = sorted(by_supplier.items(), key=lambda x: x[1], reverse=True)[:5]

    # 按 SKU 统计采购频次和数量
    sku_stats = defaultdict(lambda: {"count": 0, "quantity": 0, "amount": 0.0})
    for o in recent:
        for item in o.get("items", []):
            sku = item.get("sku", "unknown")
            sku_stats[sku]["count"] += 1
            sku_stats[sku]["quantity"] += item.get("quantity", 0)
            sku_stats[sku]["amount"] += item.get("quantity", 0) * item.get("unit_price", 0)

    top_skus = sorted(sku_stats.items(), key=lambda x: x[1]["amount"], reverse=True)[:10]

    return {
        "period": f"最近{days}天",
        "total_count": total_count,
        "total_amount": round(total_amount, 2),
        "by_status": dict(by_status),
        "top_suppliers": [{"supplier": s, "amount": round(a, 2)} for s, a in top_suppliers],
        "top_skus": [{"sku": s, **stats} for s, stats in top_skus],
        "generated_at": datetime.now().isoformat()
    }


def get_pending_approval_count() -> int:
    """
    获取待审批订单数量

    首页看板"待办任务"模块显示用

    :return: pending 状态的订单数量
    """
    orders = _load()
    return len([o for o in orders if o["status"] == "pending"])


def get_recent_orders(days: int = 7, limit: int = 10) -> List[Dict]:
    """
    获取最近的订单（首页看板展示用）

    :param days: 时间范围
    :param limit: 返回数量
    :return: 最近订单列表
    """
    orders = _load()
    cutoff = (datetime.now() - timedelta(days=days)).isoformat()
    recent = [o for o in orders if o.get("created_at", "") >= cutoff]
    return sorted(recent, key=lambda o: o.get("created_at", ""), reverse=True)[:limit]


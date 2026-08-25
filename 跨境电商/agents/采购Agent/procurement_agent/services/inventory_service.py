"""
库存服务 — MySQL 本地仓库数据库查询
──────────────────────────────────────────
提供库存 CRUD + AI 补货建议生成（供工作流和前端调用）
"""
import logging
import math
from datetime import datetime
from typing import List, Dict, Tuple, Optional
from pathlib import Path

from procurement_agent.core.db import execute_query, execute_insert
from procurement_agent.core.config import INVENTORY_FILE, SUGGESTIONS_FILE

logger = logging.getLogger("inventory_service")

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  函数式 API（供 routers/inventory.py 调用）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

import json

def _load_inventory_json() -> list:
    """从 JSON 文件加载（兼容旧接口）"""
    try:
        return json.loads(INVENTORY_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []

def _save_inventory_json(data: list):
    INVENTORY_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

def _load_suggestions_json() -> list:
    try:
        return json.loads(SUGGESTIONS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []

def _save_suggestions_json(data: list):
    SUGGESTIONS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


# 初始化文件
for f in [INVENTORY_FILE, SUGGESTIONS_FILE]:
    if not f.exists():
        f.write_text("[]", encoding="utf-8")


def list_inventory(sku_filter: str = "") -> list:
    """查询库存列表（优先从 MySQL，降级到 JSON）"""
    try:
        if sku_filter:
            rows = execute_query(
                "SELECT * FROM inventory WHERE sku LIKE :sku ORDER BY category, sku",
                {"sku": f"%{sku_filter}%"}
            )
        else:
            rows = execute_query("SELECT * FROM inventory ORDER BY category, sku")
        # Decimal → float 序列化
        for r in rows:
            for k in ("daily_sales_avg", "unit_cost"):
                if k in r and r[k] is not None:
                    r[k] = float(r[k])
        return rows
    except Exception as e:
        logger.warning(f"MySQL查询失败，降级到JSON: {e}")
        data = _load_inventory_json()
        if sku_filter:
            data = [d for d in data if sku_filter.lower() in d.get("sku", "").lower()]
        return data


def add_inventory(item) -> Tuple[bool, str, Optional[dict]]:
    """添加库存记录"""
    try:
        execute_insert(
            """INSERT INTO inventory (sku,name,category,current_stock,safety_stock,warehouse,unit_cost)
               VALUES (:sku,:name,:category,:current_stock,:safety_stock,:warehouse,:unit_cost)""",
            {"sku": item.sku, "name": item.name, "category": item.category,
             "current_stock": item.current_stock, "safety_stock": item.safety_stock,
             "warehouse": item.warehouse, "unit_cost": item.unit_cost}
        )
        return True, "添加成功", item.model_dump()
    except Exception as e:
        logger.error(f"添加库存失败: {e}")
        return False, f"添加失败: {e}", None


def update_inventory(sku: str, item) -> Tuple[bool, str, Optional[dict]]:
    """更新库存记录"""
    try:
        execute_insert(
            """UPDATE inventory SET name=:name, category=:category, current_stock=:current_stock,
               safety_stock=:safety_stock, warehouse=:warehouse, unit_cost=:unit_cost
               WHERE sku=:sku""",
            {"sku": sku, "name": item.name, "category": item.category,
             "current_stock": item.current_stock, "safety_stock": item.safety_stock,
             "warehouse": item.warehouse, "unit_cost": item.unit_cost}
        )
        return True, "更新成功", item.model_dump()
    except Exception as e:
        return False, f"更新失败: {e}", None


def delete_inventory(sku: str) -> Tuple[bool, str]:
    """删除库存记录"""
    try:
        rows = execute_insert("DELETE FROM inventory WHERE sku=:sku", {"sku": sku})
        if rows > 0:
            return True, "删除成功"
        return False, "SKU不存在"
    except Exception as e:
        return False, f"删除失败: {e}"


def batch_import_inventory(records: list) -> Tuple[int, list]:
    """批量导入库存"""
    added = 0
    errors = []
    for i, rec in enumerate(records):
        try:
            execute_insert(
                """INSERT INTO inventory (sku,name,category,current_stock,safety_stock,warehouse,unit_cost)
                   VALUES (:sku,:name,:category,:current_stock,:safety_stock,:warehouse,:unit_cost)
                   ON DUPLICATE KEY UPDATE name=:name, category=:category, current_stock=:current_stock""",
                rec
            )
            added += 1
        except Exception as e:
            errors.append({"index": i, "sku": rec.get("sku", ""), "error": str(e)})
    return added, errors


def generate_suggestions(created_by: str = "") -> list:
    """基于库存数据生成补货建议（供前端手动触发）"""
    items = list_inventory()
    suggestions = []
    import time
    for item in items:
        stock = item.get("current_stock", 0)
        safety = item.get("safety_stock", 0)
        avg_sales = float(item.get("daily_sales_avg", 0))
        if safety > 0 and stock < safety and avg_sales > 0:
            # 可售天数 = 当前库存 / 日均销量
            available_days = round(stock / avg_sales, 1) if avg_sales > 0 else 999
            if available_days < 7:  # 可售不足7天才建议补货
                gap = max(0, safety - stock + int(avg_sales * 7))
                sid = f"SUG-{datetime.now().strftime('%Y%m%d')}-{int(time.time()) % 10000:04d}"
                suggestions.append({
                    "suggestion_id": sid,
                    "sku": item["sku"],
                    "sku_name": item["name"],
                    "current_stock": stock,
                    "safety_stock": safety,
                    "suggested_quantity": gap,
                    "reason": f"可售{available_days}天，低于安全水位",
                    "priority": "high" if available_days < 3 else "normal",
                    "status": "pending",
                    "created_by": created_by,
                    "created_at": datetime.now().isoformat()
                })
                time.sleep(0.001)  # 保证 ID 唯一
    # 保存到 JSON（前端轮询用）
    existing = _load_suggestions_json()
    existing.extend(suggestions)
    _save_suggestions_json(existing)
    return suggestions


def list_suggestions(status_filter: str = "") -> list:
    """查询补货建议列表"""
    data = _load_suggestions_json()
    if status_filter:
        data = [d for d in data if d.get("status", "") == status_filter]
    return data


def update_suggestion_status(suggestion_id: str, status: str) -> Tuple[bool, str]:
    """更新补货建议状态"""
    data = _load_suggestions_json()
    for item in data:
        if item.get("suggestion_id") == suggestion_id:
            item["status"] = status
            _save_suggestions_json(data)
            return True, "状态已更新"
    return False, "建议不存在"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  类式 API（供 n8n_webhook 工作流调用）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class InventoryService:
    """库存服务：从 MySQL 查询本地仓库数据"""

    def __init__(self):
        pass

    def get_sku_inventory(
        self,
        category_list: List[str] = None,
        goods_type: str = "old",
        safety_stock_days: int = 7
    ) -> List[Dict]:
        """
        从 MySQL 查询需要补货的商品库存
        筛选逻辑：当前库存 / 日均销量 < 安全库存天数 → 需要补货

        :param category_list: 品类过滤，空=全品类
        :param goods_type: old=在售老品 / new=待上架新品
        :param safety_stock_days: 安全库存天数
        :return: 需要补货的 SKU 列表
        """
        # 构建 SQL：查出 当前库存 < 安全库存 的SKU
        conditions = ["goods_type = :goods_type"]
        params = {"goods_type": goods_type, "days": safety_stock_days}

        if category_list:
            cat_placeholders = ", ".join([f":cat{i}" for i in range(len(category_list))])
            conditions.append(f"category IN ({cat_placeholders})")
            for i, cat in enumerate(category_list):
                params[f"cat{i}"] = cat

        where_clause = " AND ".join(conditions)
        # 筛选条件：当前库存低于安全库存
        sql = f"""
            SELECT sku, name, category, current_stock, in_transit, safety_stock,
                   daily_sales_avg, unit_cost, warehouse, supplier
            FROM inventory
            WHERE {where_clause}
              AND current_stock < safety_stock
            ORDER BY (current_stock / NULLIF(safety_stock, 0)) ASC
        """

        try:
            rows = execute_query(sql, params)
        except Exception as e:
            logger.error(f"库存查询失败: {e}")
            rows = []

        # Decimal → float
        for r in rows:
            for k in ("daily_sales_avg", "unit_cost"):
                if k in r and r[k] is not None:
                    r[k] = float(r[k])

        logger.info(f"本地库查询到 {len(rows)} 条需补货SKU (品类={category_list or '全部'}, 类型={goods_type})")
        return rows

    def get_rules(self, rule_type: str = "restock", category: str = "") -> List[Dict]:
        """获取适用的采购规则"""
        sql = """
            SELECT * FROM procurement_rules
            WHERE is_active = 1
              AND (rule_type = :rule_type OR :rule_type = '')
              AND (category = :category OR category = '')
            ORDER BY category DESC
        """
        try:
            rows = execute_query(sql, {"rule_type": rule_type, "category": category})
            return rows
        except Exception as e:
            logger.error(f"规则查询失败: {e}")
            return []


inventory_service = InventoryService()

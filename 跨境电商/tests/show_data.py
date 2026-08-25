"""查看库存数据和采购规则"""
import sys
sys.path.insert(0, "agents/采购Agent")
from procurement_agent.core.db import execute_query

print("=" * 100)
print("【全部库存数据 - 20条】")
print("=" * 100)
print(f"{'SKU':30s} | {'名称':16s} | {'品类':6s} | {'当前库存':>6s} | {'安全库存':>6s} | {'日均销量':>6s} | {'在途':>4s} | {'成本':>8s} | {'供应商':16s} | {'类型'}")
print("-" * 100)

rows = execute_query(
    "SELECT sku, name, category, current_stock, safety_stock, in_transit, "
    "daily_sales_avg, unit_cost, supplier, goods_type FROM inventory ORDER BY category, sku"
)
for r in rows:
    need = "⚠️需补货" if r["current_stock"] < r["safety_stock"] else "✅充足"
    print(f"{r['sku']:30s} | {r['name']:16s} | {r['category']:6s} | {r['current_stock']:>6d} | {r['safety_stock']:>6d} | {float(r['daily_sales_avg']):>6.1f} | {r['in_transit']:>4d} | {float(r['unit_cost']):>8.2f} | {r['supplier']:16s} | {r['goods_type']}  {need}")

print(f"\n共 {len(rows)} 条")

print("\n" + "=" * 80)
print("【需补货的SKU（库存 < 安全库存）】")
print("=" * 80)
low = execute_query(
    "SELECT sku, name, category, current_stock, safety_stock, daily_sales_avg "
    "FROM inventory WHERE current_stock < safety_stock ORDER BY current_stock ASC"
)
for r in low:
    gap = r["safety_stock"] - r["current_stock"]
    days = round(r["current_stock"] / float(r["daily_sales_avg"]), 1) if float(r["daily_sales_avg"]) > 0 else 999
    print(f"  {r['sku']:30s} | {r['name']:16s} | 库存={r['current_stock']:>4d} 安全={r['safety_stock']:>4d} 缺口={gap:>4d} | 可售{days}天")
print(f"共 {len(low)} 条需补货")

print("\n" + "=" * 80)
print("【采购规则 - 7条】")
print("=" * 80)
rules = execute_query(
    "SELECT rule_name, rule_type, category, safety_stock_days, min_order_qty, "
    "max_order_qty, batch_round FROM procurement_rules ORDER BY rule_type, category"
)
for r in rules:
    print(f"  {r['rule_name']:20s} | 类型={r['rule_type']:12s} | 品类={r['category']:8s} | 安全{r['safety_stock_days']}天 | 最小{r['min_order_qty']} | 最大{r['max_order_qty']} | 批次基数{r['batch_round']}")

print("\n" + "=" * 80)
print("【AI建议量验证（手动计算对照）】")
print("=" * 80)
print("公式: 目标库存 = 安全库存 + 日均销量 × 安全天数(7)")
print("      建议量 = max(0, 目标库存 - 当前库存)")
print("      向上取整到batch_round, 限制在min~max范围")
print("-" * 80)

import math
for r in low:
    sku = r['sku']
    cat = r['category'] if 'category' in r else ''
    # get rule for this category
    rule_rows = execute_query(
        "SELECT * FROM procurement_rules WHERE rule_type='restock' AND category=:cat",
        {"cat": r['category']}
    )
    rule = rule_rows[0] if rule_rows else {}
    safety_days = rule.get("safety_stock_days", 7)
    min_qty = rule.get("min_order_qty", 50)
    max_qty = rule.get("max_order_qty", 5000)
    batch_round = rule.get("batch_round", 50)
    rule_name = rule.get("rule_name", "默认规则")

    target = r["safety_stock"] + int(float(r["daily_sales_avg"]) * safety_days)
    gap = max(0, target - r["current_stock"])
    if batch_round > 0 and gap > 0:
        gap = math.ceil(gap / batch_round) * batch_round
    gap = max(min_qty, min(gap, max_qty))
    
    print(f"  {sku:30s} | 规则={rule_name:16s} | 目标={target:>5d} 缺口={gap:>5d} (min={min_qty},max={max_qty},batch={batch_round})")

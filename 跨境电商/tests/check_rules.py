"""检查采购规则表"""
import pymysql

conn = pymysql.connect(host='localhost', user='root', password='123456',
                       database='procurement_db', charset='utf8mb4')
c = conn.cursor(pymysql.cursors.DictCursor)
c.execute("SELECT * FROM procurement_rules ORDER BY category")
rules = c.fetchall()
print(f"=== 采购规则（共{len(rules)}条） ===")
for r in rules:
    print(f"  {r.get('rule_name',''):<20} 品类={r.get('category',''):<10} "
          f"安全天数={r.get('safety_stock_days','')} "
          f"最小={r.get('min_order_qty','')} "
          f"最大={r.get('max_order_qty','')} "
          f"批量={r.get('batch_round','')} "
          f"类型={r.get('rule_type','')}")

# 验证可疑SKU
print("\n=== 验证可疑SKU ===")
import math
test_cases = [
    ("EYELINER-WATERPROOF", 5, 100, 12.0, 250),
    ("FOUNDATION-IVORY-30ML", 90, 180, 7.0, 200),
    ("MASK-TEA-TREE-5P", 450, 500, 10.0, 200),
]
for sku, cur, safe, avg, actual_ai in test_cases:
    # 查该品类规则
    c2 = conn.cursor(pymysql.cursors.DictCursor)
    c2.execute("SELECT * FROM procurement_rules WHERE category = (SELECT category FROM inventory WHERE sku=%s) AND rule_type='restock' LIMIT 1", (sku,))
    rule = c2.fetchone()
    if rule:
        sd = rule.get('safety_stock_days', 7)
        min_q = rule.get('min_order_qty', 50)
        max_q = rule.get('max_order_qty', 5000)
        br = rule.get('batch_round', 50)
        target = safe + int(avg * sd)
        gap = max(0, target - cur)
        if br > 0 and gap > 0:
            gap = math.ceil(gap / br) * br
        gap = max(min_q, min(gap, max_q))
        match = "✅" if gap == actual_ai else "❌"
        print(f"  {match} {sku}: 规则={rule.get('rule_name','')} 安全天数={sd} "
              f"target={target} gap_raw={target-cur} batch={br} "
              f"计算建议={gap} 实际AI={actual_ai}")
    else:
        print(f"  ⚠️ {sku}: 未找到规则，使用默认(7天)")
        target = safe + int(avg * 7)
        gap = max(0, target - cur)
        gap = math.ceil(gap / 50) * 50
        gap = max(50, min(gap, 5000))
        match = "✅" if gap == actual_ai else "❌"
        print(f"    计算建议={gap} 实际AI={actual_ai}")

conn.close()

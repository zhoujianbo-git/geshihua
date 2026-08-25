"""验证审核记录数据一致性"""
import pymysql

conn = pymysql.connect(host='localhost', user='root', password='123456',
                       database='procurement_db', charset='utf8mb4')
c = conn.cursor()

# 1. 查看所有审核记录
c.execute("SELECT review_id, status, suggestion_count, total_suggested_qty, total_final_qty FROM review_records ORDER BY created_at DESC LIMIT 5")
records = c.fetchall()
print("=== 审核记录 ===")
for r in records:
    print(f"  {r[0]} | 状态:{r[1]} | SKU数:{r[2]} | 建议总量:{r[3]} | 最终总量:{r[4]}")

# 2. 验证最新一条的数据一致性
if records:
    latest_id = records[0][0]
    print(f"\n=== 验证 {latest_id} 数据一致性 ===")
    
    # 查主表记录
    c.execute("SELECT total_suggested_qty, total_final_qty FROM review_records WHERE review_id=%s", (latest_id,))
    main = c.fetchone()
    main_suggested = main[0]
    main_final = main[1]
    
    # 查明细
    c.execute("SELECT sku, sku_name, current_stock, safety_stock, daily_sales_avg, ai_suggested_qty, human_modified_qty FROM review_items WHERE review_id=%s ORDER BY id", (latest_id,))
    items = c.fetchall()
    
    sum_suggested = 0
    sum_final = 0
    print(f"\n{'SKU':<30} {'当前库存':>8} {'安全库存':>8} {'日均销量':>8} {'AI建议':>8} {'人工修改':>8} {'最终量':>8}")
    print("-" * 110)
    
    for item in items:
        sku, name, cur, safe, avg, ai_qty, human_qty = item
        final_qty = human_qty if human_qty else ai_qty
        sum_suggested += ai_qty or 0
        sum_final += final_qty or 0
        
        sell_days = round(cur / avg, 1) if avg and avg > 0 else 999
        target = safe + int(avg * 7)  # 安全库存 + 日均*7天
        gap = max(0, target - cur)
        
        flag = ""
        if gap <= 0 and ai_qty and ai_qty > 0:
            flag = " ⚠️ 不应补货"
        elif ai_qty and ai_qty > 0 and gap > 0:
            # 检查batch rounding (50)
            import math
            rounded = math.ceil(gap / 50) * 50
            rounded = max(50, min(rounded, 5000))
            if rounded != ai_qty:
                flag = f" ⚠️ 应为{rounded}"
        
        print(f"  {sku:<28} {cur:>8} {safe:>8} {float(avg) if avg else 0:>8.1f} {ai_qty or 0:>8} {human_qty or '-':>8} {final_qty:>8}  可售{sell_days}天{flag}")
    
    print("-" * 110)
    print(f"  明细求和: AI建议={sum_suggested}, 最终量={sum_final}")
    print(f"  主表记录: 建议总量={main_suggested}, 最终总量={main_final}")
    
    if sum_suggested != main_suggested:
        print(f"\n  ❌ 建议总量不一致！明细和={sum_suggested}, 主表={main_suggested}")
    else:
        print(f"\n  ✅ 建议总量一致")
    
    if sum_final != main_final:
        print(f"  ❌ 最终总量不一致！明细和={sum_final}, 主表={main_final}")
    else:
        print(f"  ✅ 最终总量一致")

conn.close()

import pymysql
conn = pymysql.connect(host='127.0.0.1', user='root', password='123456', database='procurement_db', charset='utf8mb4')
cur = conn.cursor(pymysql.cursors.DictCursor)
cur.execute("SELECT review_id, status, total_suggested_qty, suggestion_count, created_at FROM review_records ORDER BY created_at DESC LIMIT 5")
rows = cur.fetchall()
print("--- DB review_records (latest 5) ---")
for r in rows:
    print(f"  {r['review_id']} | {r['status']} | qty={r['total_suggested_qty']} | count={r['suggestion_count']} | {r['created_at']}")
conn.close()
import sys
sys.path.insert(0, "agents/采购Agent")
from procurement_agent.core.db import execute_query
rows = execute_query("SELECT sku, current_stock, safety_stock, supplier FROM inventory WHERE current_stock < safety_stock AND goods_type = 'old' ORDER BY current_stock ASC")
print(f"Total: {len(rows)}")
for r in rows:
    print(f"  {r['sku']}: stock={r['current_stock']}, safety={r['safety_stock']}, supplier={r['supplier']}")

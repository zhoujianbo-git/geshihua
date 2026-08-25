import pymysql
c = pymysql.connect(host='localhost', user='root', password='123456', database='procurement_db', charset='utf8mb4')
cur = c.cursor()
cur.execute("SELECT review_id,status,total_suggested_qty,suggestion_count,created_at FROM review_records WHERE status='pending' ORDER BY created_at DESC")
for r in cur.fetchall():
    print(r)
c.close()

"""清理测试数据"""
import pymysql
c = pymysql.connect(host="127.0.0.1", port=3306, user="root", password="123456", database="procurement_db")
cur = c.cursor()
for table in ["finance_procurement_inbox", "finance_payments", "finance_ledger"]:
    cur.execute(f"DELETE FROM {table} WHERE review_id='REV-TEST-FINANCE-001'")
c.commit()
print("cleaned")
c.close()

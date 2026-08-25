import pymysql
conn = pymysql.connect(host='127.0.0.1', user='root', password='123456', database='procurement_db', charset='utf8mb4')
cur = conn.cursor()
cur.execute("ALTER TABLE review_records MODIFY trigger_type ENUM('schedule','manual','retrigger') NOT NULL DEFAULT 'schedule'")
conn.commit()
print('OK: trigger_type enum updated')
conn.close()

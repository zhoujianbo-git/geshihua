import pymysql
c = pymysql.connect(host='localhost', user='root', password='123456',
                    database='procurement_db', charset='utf8mb4')
cur = c.cursor()

# Check if column already exists
cur.execute("SHOW COLUMNS FROM review_records LIKE 'human_modifications'")
if cur.fetchone():
    print("Field already exists")
else:
    cur.execute("ALTER TABLE review_records ADD COLUMN human_modifications TEXT NULL AFTER comment")
    c.commit()
    print("OK - human_modifications field added")

cur.execute("DESCRIBE review_records")
for r in cur.fetchall():
    print(r[0], r[1], r[4])
c.close()

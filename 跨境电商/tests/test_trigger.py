"""测试修复后的触发流程"""
import httpx, time, pymysql

s = httpx.Client(base_url="http://localhost:5678", timeout=30)

# 登录n8n
r = s.post("/rest/login", json={"email": "admin@company.com", "password": "Admin123!"})
cookies = dict(r.cookies)

# 先查看当前最新审核
c = pymysql.connect(host='localhost', user='root', password='123456', database='procurement_db', charset='utf8mb4')
cur = c.cursor()
cur.execute("SELECT review_id, created_at FROM review_records ORDER BY created_at DESC LIMIT 1")
before = cur.fetchone()
print(f"触发前最新审核: {before}")

# 停用再激活工作流
s.patch("/rest/workflows/rNSEIivr3aC15tmB", cookies=cookies, json={"active": False})
time.sleep(2)
s.patch("/rest/workflows/rNSEIivr3aC15tmB", cookies=cookies, json={"active": True})
time.sleep(2)

# 触发
print("\n触发工作流...")
r2 = s.post("/webhook/procurement/manual-trigger", json={"trigger_type": "manual"})
print(f"n8n响应: {r2.text[:200]}")

# 等10秒
print("等待10秒...")
time.sleep(10)

# 检查新审核
cur.execute("SELECT review_id, status, total_suggested_qty, suggestion_count, created_at FROM review_records ORDER BY created_at DESC LIMIT 3")
print("\n最新审核:")
for row in cur.fetchall():
    print(f"  {row}")

c.close()
print("\n✅ 如果看到比之前更新的审核ID，说明工作流正常")

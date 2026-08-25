"""清除旧的等待执行，重新激活工作流"""
import httpx, json, time

s = httpx.Client(base_url="http://localhost:5678", timeout=30)

# 登录
r = s.post("/rest/login", json={"email": "admin@company.com", "password": "Admin123!"})
print(f"Login: {r.status_code}")
cookies = dict(r.cookies)

# 1. 先停用工作流
print("\n1. 停用工作流...")
r1 = s.patch("/rest/workflows/rNSEIivr3aC15tmB", cookies=cookies, json={"active": False})
print(f"   Deactivate: {r1.status_code}")
time.sleep(3)

# 2. 重新激活工作流
print("\n2. 重新激活工作流...")
r3 = s.patch("/rest/workflows/rNSEIivr3aC15tmB", cookies=cookies, json={"active": True})
print(f"   Activate: {r3.status_code}")
time.sleep(3)

# 3. 触发工作流
print("\n3. 触发工作流...")
r4 = s.post("/webhook/procurement/manual-trigger", json={"trigger_type": "manual"})
print(f"   Trigger status: {r4.status_code}")
resp_text = r4.text[:500]
print(f"   Trigger response: {resp_text}")

if "审批已拒绝" in resp_text:
    print("\n⚠️ 还是旧响应。尝试等待后再触发...")
    time.sleep(5)
    r4b = s.post("/webhook/procurement/manual-trigger", json={"trigger_type": "manual"})
    print(f"   重试 Trigger status: {r4b.status_code}")
    print(f"   重试 Trigger response: {r4b.text[:500]}")

# 4. 等待执行
print("\n4. 等待20秒让工作流执行...")
time.sleep(20)

# 5. 检查最新审核记录
import pymysql
c = pymysql.connect(host='localhost', user='root', password='123456', database='procurement_db', charset='utf8mb4')
cur = c.cursor()
cur.execute("SELECT review_id, status, total_suggested_qty, suggestion_count, created_at FROM review_records ORDER BY created_at DESC LIMIT 3")
print("\n5. 最新审核记录:")
for row in cur.fetchall():
    print(f"   {row}")
c.close()

"""清理所有旧执行，然后触发"""
import httpx, time, pymysql

s = httpx.Client(base_url="http://localhost:5678", timeout=30)

# 登录
r = s.post("/rest/login", json={"email": "admin@company.com", "password": "Admin123!"})
print(f"Login: {r.status_code}")
cookies = dict(r.cookies)

# 停用工作流
print("\n1. 停用工作流...")
s.patch("/rest/workflows/rNSEIivr3aC15tmB", cookies=cookies, json={"active": False})
time.sleep(2)

# 尝试获取所有执行并删除waiting状态的
print("\n2. 查找并清理waiting执行...")
# n8n v1.x API - 获取执行列表
r2 = s.get("/rest/executions?workflowId=rNSEIivr3aC15tmB&limit=20&status=waiting", cookies=cookies)
print(f"   waiting executions status: {r2.status_code}")
if r2.status_code == 200:
    try:
        data = r2.json().get("data", {})
        results = data.get("results", []) if isinstance(data, dict) else data if isinstance(data, list) else []
        print(f"   找到 {len(results)} 个waiting执行")
        for ex in results:
            eid = ex.get("id")
            print(f"   删除执行 {eid}...")
            dr = s.delete(f"/rest/executions/{eid}", cookies=cookies)
            print(f"     -> {dr.status_code}")
    except Exception as e:
        print(f"   解析失败: {e}")
        print(f"   raw: {r2.text[:500]}")
else:
    print(f"   raw: {r2.text[:500]}")

# 也尝试删除所有new/waiting执行
print("\n3. 清理所有未完成的执行...")
for status in ["waiting", "new", "running"]:
    r3 = s.get(f"/rest/executions?workflowId=rNSEIivr3aC15tmB&limit=50&status={status}", cookies=cookies)
    if r3.status_code == 200:
        try:
            data = r3.json().get("data", {})
            results = data.get("results", []) if isinstance(data, dict) else []
            for ex in results:
                eid = ex.get("id")
                dr = s.delete(f"/rest/executions/{eid}", cookies=cookies)
                print(f"   删除 {status} 执行 {eid}: {dr.status_code}")
        except:
            pass

time.sleep(3)

# 重新激活
print("\n4. 重新激活工作流...")
r4 = s.patch("/rest/workflows/rNSEIivr3aC15tmB", cookies=cookies, json={"active": True})
print(f"   Activate: {r4.status_code}")
time.sleep(3)

# 触发
print("\n5. 触发工作流...")
r5 = s.post("/webhook/procurement/manual-trigger", json={"trigger_type": "manual"})
print(f"   n8n响应: {r5.text[:200]}")

# 等12秒
print("\n6. 等待12秒...")
time.sleep(12)

# 检查
c = pymysql.connect(host='localhost', user='root', password='123456', database='procurement_db', charset='utf8mb4')
cur = c.cursor()
cur.execute("SELECT review_id, status, total_suggested_qty, created_at FROM review_records ORDER BY created_at DESC LIMIT 3")
print("\n7. 最新审核:")
for row in cur.fetchall():
    print(f"   {row}")
c.close()

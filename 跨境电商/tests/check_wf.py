"""检查n8n工作流并测试webhook触发"""
import httpx, json

s = httpx.Client(base_url="http://localhost:5678", timeout=10)

# 登录
r = s.post("/rest/login", json={"email": "admin@company.com", "password": "Admin123!"})
print(f"Login: {r.status_code}")
cookies = dict(r.cookies)

# 查看工作流
r2 = s.get("/rest/workflows", cookies=cookies)
wfs = r2.json().get("data", [])
print(f"\n工作流数量: {len(wfs)}")
for w in wfs:
    print(f"  id={w.get('id')} name={w.get('name')} active={w.get('active')}")

# 测试webhook触发
print("\n测试 Webhook 触发...")
r3 = httpx.post("http://localhost:5678/webhook/procurement/manual-trigger",
    json={"category_list": [], "goods_type": "old", "safety_stock_days": 7},
    timeout=30)
print(f"Webhook status: {r3.status_code}")
print(f"Webhook response: {r3.text[:500]}")

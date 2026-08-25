"""导入并激活n8n采购补货工作流"""
import httpx
import json

BASE = "http://localhost:5678"
EMAIL = "admin@company.com"
PASSWORD = "Admin123!"

client = httpx.Client(base_url=BASE, timeout=15)

# 1. Login
print("1. 登录n8n...")
r = client.post("/rest/login", json={"email": EMAIL, "password": PASSWORD})
print(f"   Login: {r.status_code}")
if r.status_code != 200:
    print(f"   Error: {r.text}")
    exit(1)

# Get the auth token from cookie and set as header
token = client.cookies.get("n8n-auth", "")
print(f"   Token: {token[:30]}...")
headers = {"browser-id": "setup", "cookie": f"n8n-auth={token}"}

# 2. Import workflow
print("\n2. 导入采购补货工作流...")
with open("n8n-workflows/采购补货工作流.json", "r", encoding="utf-8") as f:
    wf = json.load(f)

r = client.post("/rest/workflows", json={
    "name": wf["name"],
    "nodes": wf["nodes"],
    "connections": wf["connections"],
    "settings": {},
    "active": False
}, headers=headers)
print(f"   Import: {r.status_code}")
if r.status_code != 200:
    print(f"   Response: {r.text[:500]}")
    exit(1)

d = r.json()
workflow_id = d["data"]["id"]
print(f"   Workflow ID: {workflow_id}")

# 3. Activate workflow
print("\n3. 激活工作流...")
r = client.post(f"/rest/workflows/{workflow_id}/activate", headers=headers)
print(f"   Activate: {r.status_code}")
if r.status_code == 200:
    print(f"   ✅ 工作流已激活!")
else:
    print(f"   Response: {r.text[:300]}")

# 4. Summary
print(f"\n{'=' * 50}")
print(f"  n8n 配置完成!")
print(f"{'=' * 50}")
print(f"  地址:     http://localhost:5678")
print(f"  账号:     admin@company.com")
print(f"  密码:     Admin123!")
print(f"  工作流:   {wf['name']} (ID: {workflow_id})")
print(f"  Webhook:  http://localhost:5678/webhook/procurement/manual-trigger")
print(f"\n  现在可以在前端页面刷新状态查看工作流了")

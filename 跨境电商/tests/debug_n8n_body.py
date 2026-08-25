"""临时将create-review指向debug端点，查看n8n发送的原始数据"""
import httpx
import json

BASE = "http://localhost:5678"
client = httpx.Client(base_url=BASE, timeout=15)

# Login
r = client.post("/rest/login", json={"email": "admin@company.com", "password": "Admin123!"})
token = client.cookies.get("n8n-auth", "")
headers = {"cookie": f"n8n-auth={token}"}

# Get workflow
r = client.get("/rest/workflows", headers=headers)
wf_id = r.json()["data"][0]["id"]

r = client.get(f"/rest/workflows/{wf_id}", headers=headers)
wf = r.json()["data"]

# Temporarily change create-review to debug-echo
for node in wf["nodes"]:
    if node["name"] == "创建人工审核":
        node["parameters"]["url"] = "http://127.0.0.1:9002/api/v1/n8n/webhook/debug-echo"
        print(f"临时修改: 创建人工审核 → debug-echo")
        break

# Deactivate, update, reactivate
client.patch(f"/rest/workflows/{wf_id}", json={"active": False}, headers=headers)
client.patch(f"/rest/workflows/{wf_id}", json={"nodes": wf["nodes"], "connections": wf["connections"]}, headers=headers)
client.patch(f"/rest/workflows/{wf_id}", json={"active": True}, headers=headers)

# Trigger webhook
print("\n触发工作流...")
r = httpx.post(
    "http://localhost:5678/webhook/procurement/manual-trigger",
    json={"category_list": ["护肤品"], "goods_type": "old", "safety_stock_days": 7},
    timeout=60
)
print(f"Status: {r.status_code}")
print(f"Response: {r.text[:1000]}")

# Restore the URL
print("\n恢复create-review URL...")
for node in wf["nodes"]:
    if node["name"] == "创建人工审核":
        node["parameters"]["url"] = "http://127.0.0.1:9002/api/v1/n8n/webhook/create-review"
        break
client.patch(f"/rest/workflows/{wf_id}", json={"active": False}, headers=headers)
client.patch(f"/rest/workflows/{wf_id}", json={"nodes": wf["nodes"], "connections": wf["connections"]}, headers=headers)
client.patch(f"/rest/workflows/{wf_id}", json={"active": True}, headers=headers)
print("已恢复")

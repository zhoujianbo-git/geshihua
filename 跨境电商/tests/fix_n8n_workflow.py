"""修复n8n工作流 - 添加JSON body content type"""
import httpx
import json

BASE = "http://localhost:5678"
client = httpx.Client(base_url=BASE, timeout=15)

# Login
print("1. 登录n8n...")
r = client.post("/rest/login", json={"email": "admin@company.com", "password": "Admin123!"})
token = client.cookies.get("n8n-auth", "")
headers = {"cookie": f"n8n-auth={token}"}

# Get workflow
print("2. 获取工作流...")
r = client.get("/rest/workflows", headers=headers)
wfs = r.json().get("data", [])
wf_id = wfs[0]["id"] if wfs else None
print(f"   Workflow ID: {wf_id}")

if not wf_id:
    print("   没有工作流!")
    exit(1)

r = client.get(f"/rest/workflows/{wf_id}", headers=headers)
wf = r.json()["data"]
nodes = wf["nodes"]
connections = wf["connections"]

# Fix: add JSON body content type to all HTTP Request nodes
http_nodes_fixed = 0
url_fixed = 0
for node in nodes:
    if node.get("type") == "n8n-nodes-base.httpRequest":
        params = node.get("parameters", {})
        
        # Fix 1: Ensure options has bodyContentType: json
        if "options" not in params:
            params["options"] = {}
        params["options"]["bodyContentType"] = "json"
        http_nodes_fixed += 1
        
        # Fix 2: Replace localhost with 127.0.0.1
        url = params.get("url", "")
        if "localhost" in url:
            params["url"] = url.replace("localhost", "127.0.0.1")
            url_fixed += 1
        
        print(f"   {node['name']}: URL={params.get('url','N/A')}")

print(f"\n   修复了 {http_nodes_fixed} 个HTTP节点 (JSON body)")
print(f"   修复了 {url_fixed} 个URL (localhost→127.0.0.1)")

# Update workflow
print("\n3. 更新工作流...")
r = client.patch(f"/rest/workflows/{wf_id}", json={
    "nodes": nodes,
    "connections": connections,
    "active": True
}, headers=headers)
print(f"   Update: {r.status_code}")

# Test webhook
print("\n4. 测试Webhook...")
r = httpx.post(
    "http://localhost:5678/webhook/procurement/manual-trigger",
    json={"category_list": ["护肤品"], "goods_type": "old", "safety_stock_days": 7},
    timeout=120
)
print(f"   Status: {r.status_code}")
if r.status_code == 200:
    resp = r.json()
    print(f"   Response: {json.dumps(resp, ensure_ascii=False)[:500]}")
else:
    print(f"   Error: {r.text[:500]}")

print("\n完成!")

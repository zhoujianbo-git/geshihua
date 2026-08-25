"""检查并修复n8n工作流配置"""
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
token = client.cookies.get("n8n-auth", "")
headers = {"cookie": f"n8n-auth={token}"}

# 2. List workflows
print("\n2. 查看工作流列表...")
r = client.get("/rest/workflows", headers=headers)
wfs = r.json().get("data", [])
print(f"   共 {len(wfs)} 个工作流")
for w in wfs:
    print(f"   ID: {w['id']}  Name: {w['name']}  Active: {w['active']}")

# 3. Check each workflow's node URLs
for w in wfs:
    wf_id = w["id"]
    print(f"\n3. 检查工作流 [{w['name']}] 的节点URL...")
    r = client.get(f"/rest/workflows/{wf_id}", headers=headers)
    wf_data = r.json().get("data", {})
    nodes = wf_data.get("nodes", [])
    
    needs_fix = False
    for node in nodes:
        params = node.get("parameters", {})
        url = params.get("url", "")
        if url:
            print(f"   {node['name']}: {url}")
            if "localhost" in url:
                print(f"      ⚠️ 使用localhost，可能IPv6有问题，改为127.0.0.1")
                params["url"] = url.replace("localhost", "127.0.0.1")
                needs_fix = True
    
    if needs_fix:
        print(f"\n   修复工作流 {wf_id} 的URL...")
        r = client.patch(f"/rest/workflows/{wf_id}", json={
            "nodes": nodes,
            "connections": wf_data.get("connections", {}),
            "active": w["active"]
        }, headers=headers)
        print(f"   修复结果: {r.status_code}")
    else:
        print(f"   ✅ 所有URL已正确配置")

# 4. Test webhook
print("\n4. 测试Webhook触发...")
try:
    r = httpx.post(
        "http://localhost:5678/webhook/procurement/manual-trigger",
        json={"category_list": ["护肤品"], "goods_type": "old", "safety_stock_days": 7},
        timeout=60
    )
    print(f"   Webhook Status: {r.status_code}")
    resp = r.json() if r.status_code == 200 else r.text[:500]
    if isinstance(resp, dict):
        print(f"   查询SKU数: {resp.get('step1_query', {}).get('total_skus', 'N/A')}")
        print(f"   AI建议数: {resp.get('step2_ai', {}).get('total_suggestions', 'N/A')}")
        print(f"   审核单ID: {resp.get('step3_review', {}).get('review_id', 'N/A')}")
    else:
        print(f"   Response: {resp}")
except Exception as e:
    print(f"   ❌ Webhook调用失败: {e}")

print("\n✅ 配置检查完成")

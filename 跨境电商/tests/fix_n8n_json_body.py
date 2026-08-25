"""修复n8n工作流 - 改用jsonBody模式发送JSON"""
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
print("2. 获取并修改工作流...")
r = client.get("/rest/workflows", headers=headers)
wfs = r.json().get("data", [])
wf_id = wfs[0]["id"]

r = client.get(f"/rest/workflows/{wf_id}", headers=headers)
wf = r.json()["data"]
nodes = wf["nodes"]

# Rewrite HTTP Request nodes to use jsonBody instead of bodyParameters
for node in nodes:
    if node.get("type") != "n8n-nodes-base.httpRequest":
        continue
    
    name = node["name"]
    params = node["parameters"]
    url = params.get("url", "")
    
    # Build jsonBody based on node name
    if name == "查询本地仓库库存":
        json_body = '={{ JSON.stringify({ category_list: $json.category_list || [], goods_type: $json.goods_type || "old", safety_stock_days: $json.safety_stock_days || 7 }) }}'
    elif name == "AI智能分析-计算建议采购量":
        json_body = '={{ JSON.stringify({ sku_list: $json.data.sku_list || [], business_type: "restock", safety_stock_days: $json.safety_stock_days || 7 }) }}'
    elif name == "创建人工审核":
        json_body = '={{ JSON.stringify({ suggestions: $json.data.suggestions || [], trigger_type: "manual", workflow_run_id: $execution.id || "" }) }}'
    elif name == "写入采购记录":
        json_body = '={{ JSON.stringify({ records: $json.body?.modifications || [], source: "工作流自动生成", trigger_type: $json.trigger_type || "schedule" }) }}'
    elif name == "飞书消息推送-审批提醒":
        json_body = '={{ JSON.stringify({ recipients: ["procurement_manager"], message: "新采购申请已审批通过，请及时跟进供应商发货", record_ids: $json.data?.record_ids || [], urgency: "normal" }) }}'
    else:
        continue
    
    # Update node parameters
    params["sendBody"] = True
    params["specifyBody"] = "json"
    params["jsonBody"] = json_body
    # Remove old bodyParameters
    params.pop("bodyParameters", None)
    params["options"] = {}
    
    print(f"   ✅ {name}: 已改为jsonBody模式")

# Deactivate first, then update, then reactivate
print("\n3. 更新工作流...")
# First deactivate
r = client.patch(f"/rest/workflows/{wf_id}", json={"active": False}, headers=headers)
print(f"   Deactivate: {r.status_code}")

# Update nodes
r = client.patch(f"/rest/workflows/{wf_id}", json={
    "nodes": nodes,
    "connections": wf["connections"]
}, headers=headers)
print(f"   Update nodes: {r.status_code}")

# Reactivate
r = client.patch(f"/rest/workflows/{wf_id}", json={"active": True}, headers=headers)
print(f"   Activate: {r.status_code}")

# Test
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

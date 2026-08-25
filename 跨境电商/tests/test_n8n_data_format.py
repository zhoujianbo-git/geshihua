"""添加请求日志中间件到采购Agent，查看n8n发送的实际数据"""
import httpx
import json

# Test direct API call to see what happens
print("直接模拟n8n发送create-review请求...")

# First get real data from step 1 & 2
r1 = httpx.post("http://127.0.0.1:9002/api/v1/n8n/webhook/query-inventory", json={
    "category_list": ["护肤品"], "goods_type": "old", "safety_stock_days": 7
}, timeout=10)
print(f"Step1: {r1.status_code}")
inv = r1.json()
sku_list = inv.get("data", {}).get("sku_list", [])
print(f"  sku_list count: {len(sku_list)}")

r2 = httpx.post("http://127.0.0.1:9002/api/v1/n8n/webhook/ai-analysis", json={
    "sku_list": sku_list,
    "business_type": "restock",
    "safety_stock_days": 7
}, timeout=10)
print(f"Step2: {r2.status_code}")
ai = r2.json()
suggestions = ai.get("data", {}).get("suggestions", [])
print(f"  suggestions count: {len(suggestions)}")

if suggestions:
    print(f"\n  第一条建议: {json.dumps(suggestions[0], ensure_ascii=False)[:200]}")

# Step 3: Try sending like n8n would
# n8n bodyParameters sends like this:
print("\n\n测试1: 正常JSON格式")
payload1 = {
    "suggestions": suggestions,
    "trigger_type": "manual",
    "workflow_run_id": "test-123"
}
r3 = httpx.post("http://127.0.0.1:9002/api/v1/n8n/webhook/create-review", 
    json=payload1, timeout=10)
print(f"  Status: {r3.status_code}")
if r3.status_code != 200:
    print(f"  Error: {r3.text[:300]}")
else:
    print(f"  OK: {r3.json().get('data', {}).get('review_id', 'N/A')}")

# Test what n8n might actually send (suggestions as string)
print("\n测试2: suggestions作为字符串(可能的n8n序列化问题)")
import urllib.request
payload2 = json.dumps({
    "suggestions": json.dumps(suggestions),  # double-serialized
    "trigger_type": "manual", 
    "workflow_run_id": "test-456"
}).encode()
req = urllib.request.Request(
    "http://127.0.0.1:9002/api/v1/n8n/webhook/create-review",
    data=payload2,
    headers={"Content-Type": "application/json"}
)
try:
    resp = urllib.request.urlopen(req, timeout=10)
    print(f"  Status: {resp.status}")
except urllib.error.HTTPError as e:
    print(f"  Status: {e.code}")
    print(f"  Error: {e.read().decode()[:300]}")

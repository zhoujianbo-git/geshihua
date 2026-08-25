"""测试create-review端点，模拟n8n发送的数据"""
import httpx
import json

BASE = "http://127.0.0.1:9002"

# First, get inventory data (step 1)
print("Step 1: 查询库存...")
r = httpx.post(f"{BASE}/api/v1/n8n/webhook/query-inventory", json={
    "category_list": ["护肤品"],
    "goods_type": "old",
    "safety_stock_days": 7
}, timeout=10)
print(f"  Status: {r.status_code}")
inv_data = r.json()
print(f"  SKUs: {len(inv_data.get('items', []))}")

# Step 2: AI Analysis
print("\nStep 2: AI分析...")
r = httpx.post(f"{BASE}/api/v1/n8n/webhook/ai-analysis", json={
    "items": inv_data.get("items", []),
    "safety_stock_days": 7,
    "goods_type": "old"
}, timeout=10)
print(f"  Status: {r.status_code}")
ai_data = r.json()
suggestions = ai_data.get("suggestions", [])
print(f"  Suggestions: {len(suggestions)}")

# Step 3: Create review - this is where it fails
print("\nStep 3: 创建审核单...")
review_payload = {
    "workflow_id": "test-wf-001",
    "trigger_type": "manual",
    "category_list": ["护肤品"],
    "goods_type": "old",
    "safety_stock_days": 7,
    "suggestions": suggestions
}
print(f"  Payload keys: {list(review_payload.keys())}")
print(f"  Suggestions sample: {json.dumps(suggestions[0] if suggestions else {}, ensure_ascii=False)[:200]}")

r = httpx.post(f"{BASE}/api/v1/n8n/webhook/create-review", json=review_payload, timeout=10)
print(f"  Status: {r.status_code}")
if r.status_code != 200:
    print(f"  Error: {r.text[:500]}")
else:
    print(f"  Review: {json.dumps(r.json(), ensure_ascii=False)[:300]}")

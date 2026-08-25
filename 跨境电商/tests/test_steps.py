import requests, json

# Step 1: Query inventory
print("=== Step 1: query-inventory ===")
r1 = requests.post('http://localhost:9002/api/v1/n8n/webhook/query-inventory',
    json={"category_list": [], "goods_type": "old", "safety_stock_days": 7}, timeout=10)
print(f'status: {r1.status_code}')
d1 = r1.json()
skus = d1.get('data', {}).get('sku_list', [])
print(f'skus: {len(skus)}')

# Step 2: AI analysis with human_override
print("\n=== Step 2: ai-analysis ===")
r2 = requests.post('http://localhost:9002/api/v1/n8n/webhook/ai-analysis',
    json={
        "sku_list": skus, "business_type": "restock", "safety_stock_days": 7,
        "human_override": {"TONER-ROSE-200ML": 300},
        "reject_reason": "test", "source_review_id": "REV-TEST"
    }, timeout=15)
print(f'status: {r2.status_code}')
d2 = r2.json()
sugs = d2.get('data', {}).get('suggestions', [])
print(f'suggestions: {len(sugs)}')
toner = [s for s in sugs if s['sku'] == 'TONER-ROSE-200ML']
if toner:
    print(f'TONER qty: {toner[0]["suggested_quantity"]}, rule: {toner[0]["applied_rule"]}')

# Step 3: Create review
print("\n=== Step 3: create-review ===")
r3 = requests.post('http://localhost:9002/api/v1/n8n/webhook/create-review',
    json={
        "suggestions": sugs, "trigger_type": "retrigger",
        "workflow_run_id": "", "source_review_id": "REV-TEST", "reject_reason": "test"
    }, timeout=10)
print(f'status: {r3.status_code}')
d3 = r3.json()
print(f'review_id: {d3.get("data",{}).get("review_id")}')
print(f'count: {d3.get("data",{}).get("suggestion_count")}')

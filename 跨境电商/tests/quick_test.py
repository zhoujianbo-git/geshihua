import httpx, json

BASE = "http://localhost:9002"

# 1. Health
print("=== 1. Health Check ===")
r = httpx.get(f"{BASE}/health", timeout=5)
print(f"  {r.json()}")

# 2. Query Inventory
print("\n=== 2. Query Inventory ===")
r = httpx.post(f"{BASE}/api/v1/n8n/webhook/query-inventory", json={
    "category_list": [],
    "goods_type": "old",
    "safety_stock_days": 7
}, timeout=10)
d = r.json()
sku_list = d["data"]["sku_list"]
print(f"  Returned {d['data']['total_count']} SKUs needing restock")
for s in sku_list[:5]:
    print(f"  {s['sku']} stock={s['current_stock']} supplier={s.get('supplier','')}")

# 3. AI Analysis
print("\n=== 3. AI Analysis ===")
r = httpx.post(f"{BASE}/api/v1/n8n/webhook/ai-analysis", json={
    "sku_list": sku_list,
    "business_type": "restock",
    "safety_stock_days": 7
}, timeout=10)
d = r.json()
suggestions = d["data"]["suggestions"]
print(f"  Generated {len(suggestions)} suggestions")
for s in suggestions[:3]:
    print(f"  {s['sku']} -> suggest {s['suggested_quantity']} units | rule: {s.get('applied_rule','')}")

# 4. Create Review
print("\n=== 4. Create Review ===")
r = httpx.post(f"{BASE}/api/v1/n8n/webhook/create-review", json={
    "suggestions": suggestions,
    "trigger_type": "manual",
    "workflow_run_id": "TEST-RUN-001"
}, timeout=10)
d = r.json()
review_id = d["data"]["review_id"]
print(f"  review_id={review_id}, suggestions={d['data']['suggestion_count']}")

# 5. Check review detail
print("\n=== 5. Review Detail ===")
r = httpx.get(f"{BASE}/api/v1/procurement/review/detail/{review_id}", timeout=5)
d = r.json()
if d.get("code") == 200 and d.get("data"):
    items = d["data"].get("items", [])
    print(f"  Status: {d['data']['status']}, Items: {len(items)}")
    for it in items[:3]:
        print(f"  {it['sku']} ai_qty={it['ai_suggested_qty']}")

# 6. Approve callback
print("\n=== 6. Approve Callback ===")
modifications = {s["sku"]: s["suggested_quantity"] for s in suggestions}
if suggestions:
    modifications[suggestions[0]["sku"]] = max(50, suggestions[0]["suggested_quantity"] - 50)
r = httpx.post(f"{BASE}/api/v1/n8n/webhook/review-callback", json={
    "review_id": review_id,
    "status": "approved",
    "approver": "陈总",
    "modifications": modifications,
    "comment": "审批通过，首个SKU量已调整"
}, timeout=10)
d = r.json()
print(f"  Status: {d['data']['status']}, Approver: {d['data']['approver']}")

# 7. Write Record
print("\n=== 7. Write Record ===")
records = []
for s in suggestions[:3]:
    records.append({
        "sku": s["sku"],
        "sku_name": s["name"],
        "category": s.get("category", ""),
        "quantity": s["suggested_quantity"],
        "unit_cost": s.get("unit_cost", 0),
        "supplier": s.get("supplier", ""),
        "warehouse": s.get("warehouse", "")
    })
r = httpx.post(f"{BASE}/api/v1/n8n/webhook/write-record", json={
    "records": records,
    "review_id": review_id,
    "source": "工作流自动生成",
    "trigger_type": "schedule"
}, timeout=10)
d = r.json()
print(f"  Record IDs: {d['data']['record_ids']}")

# 8. Notify
print("\n=== 8. Notify ===")
r = httpx.post(f"{BASE}/api/v1/n8n/webhook/notify", json={
    "recipients": ["procurement_manager"],
    "message": "新采购申请已审批通过",
    "record_ids": d["data"]["record_ids"],
    "urgency": "normal"
}, timeout=10)
d = r.json()
print(f"  message_id: {d['data']['message_id']}")

# 9. Review list
print("\n=== 9. Review List (all) ===")
r = httpx.get(f"{BASE}/api/v1/procurement/review/list?status=all", timeout=5)
d = r.json()
print(f"  Total reviews: {d.get('total', len(d.get('data', [])))}")

# 10. Inventory API
print("\n=== 10. Inventory API ===")
r = httpx.get(f"{BASE}/api/v1/procurement/inventory", timeout=5)
d = r.json()
print(f"  Total inventory items: {len(d['data'])}")

print("\n=== ALL TESTS PASSED ===")

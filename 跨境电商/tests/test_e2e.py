"""端到端测试：审核通过 → Excel生成 → 预算校验 → 创建采购单 → 飞书通知"""
import httpx
import json

BASE = "http://localhost:9002"

# 1. 检查pending审核
print("=" * 60)
print("Step 1: 查找待审核记录")
r = httpx.get(f"{BASE}/api/v1/procurement/review/list?status=pending")
data = r.json().get("data", [])
print(f"  找到 {len(data)} 条待审核记录")
if data:
    review_id = data[0]["review_id"]
    print(f"  使用: {review_id}")
else:
    print("  没有待审核记录，模拟审批已有记录...")
    # 查看已有approved记录
    r2 = httpx.get(f"{BASE}/api/v1/procurement/review/list?status=approved")
    approved = r2.json().get("data", [])
    if approved:
        review_id = approved[0]["review_id"]
        print(f"  使用已有审核记录: {review_id}")
    else:
        print("  无任何审核记录，无法测试")
        exit(1)

# 2. 获取审核详情
print(f"\nStep 2: 获取审核详情 {review_id}")
r = httpx.get(f"{BASE}/api/v1/procurement/review/detail/{review_id}")
detail = r.json()
if detail.get("code") == 200:
    items = detail["data"].get("items", [])
    print(f"  SKU数: {len(items)}")
    if items:
        print(f"  第一条: {items[0].get('sku')} - {items[0].get('sku_name')}")
else:
    print(f"  获取失败: {detail}")

# 3. 测试预算校验
print(f"\nStep 3: 预算校验")
total_qty = sum(i.get("ai_suggested_qty", 0) for i in items) if items else 0
r = httpx.post(f"{BASE}/api/v1/procurement/finance/budget-check", json={
    "review_id": review_id,
    "items": items,
    "total_qty": total_qty
})
budget = r.json()
print(f"  {json.dumps(budget.get('data', {}), ensure_ascii=False, indent=2)[:500]}")

# 4. 测试采购单生成
print(f"\nStep 4: 生成采购单")
r = httpx.post(f"{BASE}/api/v1/procurement/finance/create-purchase-order", json={
    "review_id": review_id,
    "approver": "测试飞书debug",
    "items": items,
    "total_qty": total_qty,
    "budget_check_passed": True,
    "comment": "端到端测试"
})
po = r.json()
po_data = po.get("data", {})
print(f"  采购单号: {po_data.get('purchase_order_id')}")
print(f"  记录数: {po_data.get('records_count')}")
print(f"  状态: {po_data.get('status')}")
print(f"  总成本: ¥{po_data.get('total_cost', 0):,.2f}")

# 5. 查询采购记录
print(f"\nStep 5: 查询采购记录")
r = httpx.get(f"{BASE}/api/v1/procurement/finance/records?review_id={review_id}")
records = r.json().get("data", [])
print(f"  共 {len(records)} 条记录")
for rec in records[:3]:
    print(f"    {rec['record_id']} | {rec['sku_name']} | {rec['quantity']}件 | ¥{rec.get('total_cost',0):,.2f} | {rec['approval_status']}")

# 6. 测试完整审批回调（模拟前端审批通过）
print(f"\nStep 6: 模拟完整审批回调")
r = httpx.post(f"{BASE}/api/v1/n8n/webhook/review-callback", json={
    "review_id": review_id,
    "status": "approved",
    "approver": "测试飞书debug",
    "modifications": {},
    "comment": "端到端测试 - 请处理采购事宜"
}, timeout=30)
result = r.json()
d = result.get("data", {})
print(f"  响应码: {result.get('code')}")
print(f"  Excel: {d.get('excel_filename', 'N/A')}")
budget_check = d.get('budget_check', {})
print(f"  预算: {budget_check.get('message', 'N/A') if budget_check else 'N/A'}")
po_result = d.get('purchase_order', {})
print(f"  采购单: {po_result.get('purchase_order_id', 'N/A') if po_result else 'N/A'}")
feishu = d.get('feishu_result', {})
print(f"  飞书: {feishu.get('msg', 'N/A') if feishu else 'N/A'}")

print("\n" + "=" * 60)
print("✅ 端到端测试完成!")

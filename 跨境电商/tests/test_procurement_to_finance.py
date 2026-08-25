"""
端到端测试：采购 → 财务 全流程
测试两条路径：
  路径A: 采购触发 → AI分析 → 审核通过 → 财务拨款 → 记账 → 归档
  路径B: 采购触发 → AI分析 → 审核通过 → 财务驳回
"""
import requests
import json
import time

PROCUREMENT = "http://localhost:9002"
FINANCE = "http://localhost:9003"

def log(title, ok=True):
    icon = "✅" if ok else "❌"
    print(f"  {icon} {title}")

def test_approve_flow():
    """路径A: 全流程通过（采购→财务→拨款）"""
    print("\n" + "=" * 60)
    print("  路径A: 采购审核通过 → 财务拨款 → 记账 → 归档")
    print("=" * 60)

    # Step 1: 触发采购工作流
    print("\n  [Step 1] 触发采购工作流...")
    r = requests.post(f"{PROCUREMENT}/api/v1/procurement/workflow/trigger", json={
        "category_list": ["护肤品"],
        "goods_type": "old",
        "safety_stock_days": 7
    }, timeout=60)
    log(f"触发状态: {r.status_code}")
    data = r.json()
    review_id = data.get("data", {}).get("review_id", "")
    if not review_id:
        log("未生成审核单，跳过", False)
        return None
    log(f"审核单号: {review_id}")

    # Step 2: 采购审核通过
    print(f"\n  [Step 2] 采购审核通过: {review_id}")
    r2 = requests.post(f"{PROCUREMENT}/api/v1/n8n/webhook/review-callback", json={
        "review_id": review_id,
        "status": "approved",
        "approver": "陈总",
        "modifications": {},
        "comment": "测试审批通过"
    }, timeout=60)
    log(f"审核回调状态: {r2.status_code}")
    d2 = r2.json()
    log(f"预算校验: {d2.get('data', {}).get('budget_check', {}).get('passed', 'N/A')}")
    log(f"采购单号: {d2.get('data', {}).get('purchase_order', {}).get('purchase_order_id', 'N/A')}")
    log(f"飞书通知: {d2.get('data', {}).get('feishu_result', {}).get('code', 'N/A')}")

    # Step 3: 检查财务收件箱
    print(f"\n  [Step 3] 检查财务收件箱...")
    time.sleep(2)  # 等待财务工作流处理
    r3 = requests.get(f"{FINANCE}/api/v1/finance/inbox?limit=5")
    inbox_data = r3.json().get("data", [])
    found = [i for i in inbox_data if i.get("review_id") == review_id]
    if found:
        log(f"财务收件箱已收到: {review_id}, 状态={found[0].get('status')}")
    else:
        log(f"财务收件箱未找到 {review_id}（可能工作流未自动触发）", False)

    # Step 4: 财务确认拨款
    print(f"\n  [Step 4] 财务确认拨款: {review_id}")
    r4 = requests.get(f"{FINANCE}/api/v1/finance/finance-review-callback", params={
        "review_id": review_id,
        "status": "approved",
        "reviewer": "财务主管"
    }, timeout=30)
    log(f"拨款回调状态: {r4.status_code}")
    d4 = r4.json()
    log(f"拨款结果: {d4.get('message', d4.get('data', {}).get('message', str(d4)[:100]))}")

    # Step 5: 防重复测试 - 再次点击拨款
    print(f"\n  [Step 5] 防重复测试 - 再次点击拨款...")
    r5 = requests.get(f"{FINANCE}/api/v1/finance/finance-review-callback", params={
        "review_id": review_id,
        "status": "approved",
        "reviewer": "财务主管"
    }, timeout=30)
    log(f"重复拨款状态: {r5.status_code}")
    d5 = r5.json()
    is_dup = "已处理" in d5.get("message", "") or "已处理" in str(d5)
    log(f"防重复生效: {is_dup} -> {d5.get('message', str(d5)[:100])}")

    # Step 6: 验证拨款记录和记账凭证
    print(f"\n  [Step 6] 验证拨款记录和记账凭证...")
    r6a = requests.get(f"{FINANCE}/api/v1/finance/payments?limit=5")
    payments = r6a.json().get("data", [])
    found_pay = [p for p in payments if p.get("review_id") == review_id]
    if found_pay:
        log(f"拨款记录: {found_pay[0].get('payment_id')}, ¥{found_pay[0].get('amount')}, 状态={found_pay[0].get('status')}")
    else:
        log("未找到拨款记录", False)

    r6b = requests.get(f"{FINANCE}/api/v1/finance/ledger?limit=10")
    ledger = r6b.json().get("data", [])
    found_ledger = [l for l in ledger if l.get("review_id") == review_id]
    if found_ledger:
        log(f"记账凭证: {len(found_ledger)} 条 (借贷双录)")
    else:
        log("未找到记账凭证", False)

    return review_id


def test_reject_flow():
    """路径B: 财务驳回"""
    print("\n" + "=" * 60)
    print("  路径B: 采购审核通过 → 财务驳回")
    print("=" * 60)

    # Step 1: 触发采购工作流
    print("\n  [Step 1] 触发采购工作流...")
    r = requests.post(f"{PROCUREMENT}/api/v1/procurement/workflow/trigger", json={
        "category_list": ["面膜"],
        "goods_type": "old",
        "safety_stock_days": 7
    }, timeout=60)
    log(f"触发状态: {r.status_code}")
    data = r.json()
    review_id = data.get("data", {}).get("review_id", "")
    if not review_id:
        log("未生成审核单，跳过", False)
        return None
    log(f"审核单号: {review_id}")

    # Step 2: 采购审核通过
    print(f"\n  [Step 2] 采购审核通过: {review_id}")
    r2 = requests.post(f"{PROCUREMENT}/api/v1/n8n/webhook/review-callback", json={
        "review_id": review_id,
        "status": "approved",
        "approver": "陈总",
        "modifications": {},
        "comment": "测试-待财务驳回"
    }, timeout=60)
    log(f"审核回调状态: {r2.status_code}")

    # Step 3: 检查财务收件箱
    print(f"\n  [Step 3] 检查财务收件箱...")
    time.sleep(2)
    r3 = requests.get(f"{FINANCE}/api/v1/finance/inbox?limit=5")
    inbox_data = r3.json().get("data", [])
    found = [i for i in inbox_data if i.get("review_id") == review_id]
    if found:
        log(f"财务收件箱已收到: {review_id}, 状态={found[0].get('status')}")
    else:
        log(f"财务收件箱未找到 {review_id}（可能工作流未自动触发）", False)

    # Step 4: 财务驳回
    print(f"\n  [Step 4] 财务驳回: {review_id}")
    r4 = requests.get(f"{FINANCE}/api/v1/finance/finance-review-callback", params={
        "review_id": review_id,
        "status": "rejected",
        "reviewer": "财务主管",
        "reason": "预算不足，暂缓采购"
    }, timeout=30)
    log(f"驳回回调状态: {r4.status_code}")
    d4 = r4.json()
    log(f"驳回结果: {d4.get('message', d4.get('data', {}).get('message', str(d4)[:100]))}")

    # Step 5: 防重复测试 - 再次驳回
    print(f"\n  [Step 5] 防重复测试 - 再次驳回...")
    r5 = requests.get(f"{FINANCE}/api/v1/finance/finance-review-callback", params={
        "review_id": review_id,
        "status": "rejected",
        "reviewer": "财务主管",
        "reason": "再次驳回"
    }, timeout=30)
    log(f"重复驳回状态: {r5.status_code}")
    d5 = r5.json()
    is_dup = "已处理" in d5.get("message", "") or "已驳回" in str(d5)
    log(f"防重复生效: {is_dup} -> {d5.get('message', str(d5)[:100])}")

    # Step 6: 确认没有产生拨款记录
    print(f"\n  [Step 6] 确认未产生拨款记录...")
    r6 = requests.get(f"{FINANCE}/api/v1/finance/payments?limit=5")
    payments = r6.json().get("data", [])
    found_pay = [p for p in payments if p.get("review_id") == review_id]
    if not found_pay:
        log("确认无拨款记录（驳回成功）")
    else:
        log(f"异常：驳然后仍有拨款记录: {found_pay[0].get('payment_id')}", False)

    return review_id


if __name__ == "__main__":
    print("🔍 采购→财务 端到端测试")
    print(f"📍 采购Agent: {PROCUREMENT}")
    print(f"📍 财务Agent: {FINANCE}")

    # 路径A: 全流程通过
    try:
        test_approve_flow()
    except requests.ConnectionError as e:
        print(f"  ❌ 无法连接服务: {e}")
    except Exception as e:
        print(f"  ❌ 测试异常: {e}")

    # 路径B: 财务驳回
    try:
        test_reject_flow()
    except requests.ConnectionError as e:
        print(f"  ❌ 无法连接服务: {e}")
    except Exception as e:
        print(f"  ❌ 测试异常: {e}")

    print("\n" + "=" * 60)
    print("  全部测试完成！")
    print("=" * 60)

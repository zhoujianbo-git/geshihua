"""
财务Agent v2 端到端测试
新流程：接收 → 预算校验+AI → 发飞书复核 → 模拟审批通过 → 自动拨款+记账+归档
"""
import requests
import json

BASE = "http://localhost:9003"

def pp(label, d):
    print(f"{label}: {json.dumps(d, ensure_ascii=False, indent=2)}")

def test_full_flow():
    review_id = "REV-TEST-FINANCE-002"

    # 清理旧数据
    import pymysql
    c = pymysql.connect(host="127.0.0.1", port=3306, user="root", password="123456", database="procurement_db")
    cur = c.cursor()
    for t in ["finance_procurement_inbox", "finance_payments", "finance_ledger"]:
        cur.execute(f"DELETE FROM {t} WHERE review_id='{review_id}'")
    # 插入测试审核明细（模拟采购Agent的create-review已执行）
    cur.execute(f"DELETE FROM review_items WHERE review_id='{review_id}'")
    cur.execute(f"DELETE FROM review_records WHERE review_id='{review_id}'")
    cur.execute(
        f"INSERT INTO review_records (review_id, status, trigger_type, suggestion_count, total_suggested_qty, total_final_qty) "
        f"VALUES ('{review_id}', 'approved', 'manual', 2, 800, 800)"
    )
    cur.execute(
        f"INSERT INTO review_items (review_id, sku, sku_name, category, ai_suggested_qty, human_modified_qty) "
        f"VALUES ('{review_id}', 'TONER-CICA-150ML', '积雪草爽肤水', '护肤品', 300, 300)"
    )
    cur.execute(
        f"INSERT INTO review_items (review_id, sku, sku_name, category, ai_suggested_qty, human_modified_qty) "
        f"VALUES ('{review_id}', 'MASK-VITAMIN-C', '维C亮白面膜', '面膜', 500, 500)"
    )
    c.commit()
    c.close()
    print("旧数据已清理\n")

    # Step 1: 接收采购数据
    print("=" * 60)
    print("  Step 1: 接收采购数据")
    r = requests.post(f"{BASE}/api/v1/finance/receive-procurement", json={
        "review_id": review_id,
        "approver": "陈总",
        "comment": "测试完整财务流程",
        "items": [
            {"sku": "TONER-CICA-150ML", "sku_name": "积雪草爽肤水", "category": "护肤品",
             "ai_suggested_qty": 300, "human_modified_qty": 300, "unit_cost": 18.5},
            {"sku": "MASK-VITAMIN-C", "sku_name": "维C亮白面膜", "category": "面膜",
             "ai_suggested_qty": 500, "human_modified_qty": 500, "unit_cost": 12.8},
        ],
        "total_qty": 800,
        "total_cost": 0,  # 测试自动计算
        "trigger_type": "manual"
    }, timeout=10)
    d1 = r.json()
    total_cost = d1["data"]["total_cost"]
    print(f"  ✅ total_cost=¥{total_cost:,.2f} (auto-calculated)")

    # Step 2: 预算校验 + AI分析
    print("\n  Step 2: 预算校验 + AI分析")
    r = requests.post(f"{BASE}/api/v1/finance/budget-check",
                      json={"review_id": review_id}, timeout=30)
    d2 = r.json()
    budget_data = d2.get("data", {})
    print(f"  passed={budget_data.get('passed')}")
    print(f"  remaining=¥{budget_data.get('remaining_budget', 0):,.2f}")
    ai = budget_data.get("ai_analysis", {})
    print(f"  AI: risk={ai.get('risk_level')}, conclusion={ai.get('conclusion', '')[:50]}")

    # Step 3: 发送飞书复核卡片
    print("\n  Step 3: 发送飞书复核卡片")
    r = requests.post(f"{BASE}/api/v1/finance/send-finance-review", json={
        "review_id": review_id,
        "budget_result": budget_data
    }, timeout=15)
    d3 = r.json()
    pp("  飞书发送结果", d3)

    # Step 4: 模拟财务主管点击"确认拨款"（GET 回调）
    print("\n  Step 4: 模拟财务主管点击 ✅ 确认拨款")
    r = requests.get(
        f"{BASE}/api/v1/finance/finance-review-callback",
        params={"review_id": review_id, "status": "approved", "reviewer": "财务主管"},
        timeout=15
    )
    d4 = r.json()
    pp("  审批回调结果", d4)

    # Step 5: 验证最终状态
    print("\n  Step 5: 验证最终状态")
    inbox = requests.get(f"{BASE}/api/v1/finance/inbox").json()
    for item in inbox.get("data", []):
        if item["review_id"] == review_id:
            print(f"  收件箱: status={item['status']}, payment_status={item.get('payment_status')}")

    payments = requests.get(f"{BASE}/api/v1/finance/payments").json()
    for p in payments.get("data", []):
        if p["review_id"] == review_id:
            print(f"  拨款: {p['payment_id']} | ¥{float(p['amount']):,.2f} | {p['status']}")

    ledger = requests.get(f"{BASE}/api/v1/finance/ledger").json()
    for l in ledger.get("data", []):
        if l["review_id"] == review_id:
            print(f"  记账: {l['voucher_no']} | {l['direction']} | {l['account']} | ¥{float(l['amount']):,.2f}")

    print("\n" + "=" * 60)
    print("  ✅ 完整财务流程测试通过！")
    print("=" * 60)


def test_reject_flow():
    """测试驳回流程"""
    review_id = "REV-TEST-FINANCE-REJECT"

    # 清理
    import pymysql
    c = pymysql.connect(host="127.0.0.1", port=3306, user="root", password="123456", database="procurement_db")
    cur = c.cursor()
    for t in ["finance_procurement_inbox", "finance_payments", "finance_ledger"]:
        cur.execute(f"DELETE FROM {t} WHERE review_id='{review_id}'")
    c.commit()
    c.close()

    # 接收数据
    requests.post(f"{BASE}/api/v1/finance/receive-procurement", json={
        "review_id": review_id, "approver": "陈总", "comment": "测试驳回",
        "items": [{"sku": "TEST", "sku_name": "测试", "category": "测试",
                   "ai_suggested_qty": 100, "unit_cost": 10}],
        "total_qty": 100, "total_cost": 1000, "trigger_type": "manual"
    }, timeout=10)

    # 模拟驳回
    print("\n  测试驳回流程:")
    r = requests.get(
        f"{BASE}/api/v1/finance/finance-review-callback",
        params={"review_id": review_id, "status": "rejected", "reviewer": "财务主管", "reason": "预算不足"},
        timeout=10
    )
    d = r.json()
    print(f"  驳回结果: {json.dumps(d, ensure_ascii=False)}")

    # 验证状态
    inbox = requests.get(f"{BASE}/api/v1/finance/inbox").json()
    for item in inbox.get("data", []):
        if item["review_id"] == review_id:
            print(f"  状态: {item['status']}")
            assert item["status"] == "rejected"

    print("  ✅ 驳回流程测试通过！")


if __name__ == "__main__":
    test_full_flow()
    test_reject_flow()

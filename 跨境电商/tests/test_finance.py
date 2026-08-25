"""
财务Agent 端到端测试
模拟采购审批通过后 → 财务全流程：接收 → 预算校验 → 拨款 → 记账 → 归档
"""
import requests
import json

BASE = "http://localhost:9003"

def test_health():
    r = requests.get(f"{BASE}/health")
    print(f"[1] Health: {r.json()}")
    assert r.status_code == 200

def test_receive_procurement():
    """模拟采购审批通过后推送全量数据"""
    payload = {
        "review_id": "REV-TEST-FINANCE-001",
        "approver": "陈总",
        "comment": "测试财务流程",
        "items": [
            {"sku": "TONER-CICA-150ML", "sku_name": "积雪草舒缓爽肤水", "category": "护肤品",
             "ai_suggested_qty": 400, "human_modified_qty": 400, "unit_cost": 18.5},
            {"sku": "MASK-VITAMIN-C", "sku_name": "维C亮白面膜", "category": "面膜",
             "ai_suggested_qty": 600, "human_modified_qty": 600, "unit_cost": 12.8},
        ],
        "total_qty": 1000,
        "total_cost": 0,  # 测试自动计算
        "budget_check": {"passed": True},
        "purchase_order": {"purchase_order_id": "PO-TEST-001"},
        "trigger_type": "manual"
    }
    r = requests.post(f"{BASE}/api/v1/finance/receive-procurement", json=payload, timeout=10)
    d = r.json()
    print(f"[2] 接收采购数据: {json.dumps(d, ensure_ascii=False, indent=2)}")
    assert d.get("code") == 200
    # 验证 total_cost 自动计算: 400*18.5 + 600*12.8 = 7400 + 7680 = 15080
    assert d["data"]["total_cost"] == 15080.0, f"Expected 15080, got {d['data']['total_cost']}"
    print(f"    total_cost 自动计算正确: ¥{d['data']['total_cost']:,.2f}")

def test_budget_check():
    """预算校验"""
    r = requests.post(f"{BASE}/api/v1/finance/budget-check", json={"review_id": "REV-TEST-FINANCE-001"}, timeout=30)
    d = r.json()
    print(f"[3] 预算校验: {json.dumps(d, ensure_ascii=False, indent=2)}")
    if d.get("code") == 200:
        data = d["data"]
        print(f"    passed={data['passed']}, cost=¥{data['total_cost']:,.2f}, "
              f"remaining=¥{data['remaining_budget']:,.2f}")
        if "ai_analysis" in data:
            ai = data["ai_analysis"]
            print(f"    AI分析: risk={ai.get('risk_level')}, "
                  f"suggestions={len(ai.get('suggestions', []))}")
    else:
        print(f"    ERROR: {d.get('message')}")

def test_payment():
    """拨款"""
    r = requests.post(f"{BASE}/api/v1/finance/payment", json={
        "review_id": "REV-TEST-FINANCE-001",
        "amount": 15080.0,
        "payment_method": "bank_transfer",
        "note": "测试拨款"
    }, timeout=10)
    d = r.json()
    print(f"[4] 拨款: {json.dumps(d, ensure_ascii=False, indent=2)}")
    assert d.get("code") == 200
    print(f"    payment_id={d['data']['payment_id']}")

def test_ledger():
    """记账"""
    r = requests.post(f"{BASE}/api/v1/finance/ledger", json={
        "review_id": "REV-TEST-FINANCE-001",
        "debit_account": "采购支出",
        "credit_account": "银行存款",
        "amount": 15080.0
    }, timeout=10)
    d = r.json()
    print(f"[5] 记账: {json.dumps(d, ensure_ascii=False, indent=2)}")
    assert d.get("code") == 200
    print(f"    voucher_no={d['data']['voucher_no']}")

def test_archive():
    """归档"""
    r = requests.post(f"{BASE}/api/v1/finance/archive", json={
        "review_id": "REV-TEST-FINANCE-001"
    }, timeout=10)
    d = r.json()
    print(f"[6] 归档: {json.dumps(d, ensure_ascii=False, indent=2)}")
    assert d.get("code") == 200

def test_query_inbox():
    """查询收件箱"""
    r = requests.get(f"{BASE}/api/v1/finance/inbox")
    d = r.json()
    print(f"[7] 收件箱: {d.get('total', 0)} 条")
    for item in d.get("data", []):
        print(f"    {item['review_id']} | status={item['status']} | "
              f"cost=¥{float(item.get('total_cost', 0)):,.2f}")

def test_query_payments():
    """查询拨款记录"""
    r = requests.get(f"{BASE}/api/v1/finance/payments")
    d = r.json()
    print(f"[8] 拨款记录: {d.get('total', 0)} 条")
    for item in d.get("data", []):
        print(f"    {item['payment_id']} | ¥{float(item.get('amount', 0)):,.2f} | {item['status']}")

def test_query_ledger():
    """查询记账凭证"""
    r = requests.get(f"{BASE}/api/v1/finance/ledger")
    d = r.json()
    print(f"[9] 记账凭证: {d.get('total', 0)} 条")
    for item in d.get("data", []):
        print(f"    {item['voucher_no']} | {item['direction']} | "
              f"{item['account']} | ¥{float(item.get('amount', 0)):,.2f}")


if __name__ == "__main__":
    print("=" * 60)
    print("  财务Agent 端到端测试")
    print("=" * 60)

    # 清理旧测试数据
    try:
        from finance_agent.core.db import execute_insert
    except ImportError:
        pass

    tests = [
        test_health,
        test_receive_procurement,
        test_budget_check,
        test_payment,
        test_ledger,
        test_archive,
        test_query_inbox,
        test_query_payments,
        test_query_ledger,
    ]

    passed = 0
    failed = 0
    for t in tests:
        try:
            t()
            passed += 1
        except Exception as e:
            print(f"  ❌ {t.__name__} 失败: {e}")
            failed += 1
        print()

    print(f"\n{'='*60}")
    print(f"  结果: {passed} 通过, {failed} 失败")
    print(f"{'='*60}")

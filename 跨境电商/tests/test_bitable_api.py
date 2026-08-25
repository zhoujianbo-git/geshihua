"""Test feishu bitable + finance ledger APIs"""
import requests
import json

PROCUREMENT = "http://localhost:9002"
FINANCE = "http://localhost:9003"

def test():
    print("=" * 50)
    print("  Test 1: Bitable test-push")
    r = requests.post(f"{PROCUREMENT}/api/v1/procurement/bitable/test-push", json={
        "task_content": "减少积雪草舒缓爽肤水库存200件，紧急补货维C亮白面膜500件",
        "task_type": "inventory_adjust",
        "priority": "urgent"
    })
    print(f"  Status: {r.status_code}")
    print(f"  Result: {r.json()}")

    print("\n  Test 2: Bitable test-push (normal)")
    r = requests.post(f"{PROCUREMENT}/api/v1/procurement/bitable/test-push", json={
        "task_content": "增加玻尿酸精华液采购300件",
        "task_type": "restock_request",
        "priority": "normal"
    })
    print(f"  Status: {r.status_code}")
    print(f"  Result: {r.json()}")

    print("\n  Test 3: List pending tasks")
    r = requests.get(f"{PROCUREMENT}/api/v1/procurement/bitable/tasks?status=pending&limit=10")
    print(f"  Status: {r.status_code}")
    data = r.json()
    print(f"  Total: {data.get('total')}")
    for t in data.get('data', []):
        print(f"    [{t['priority']}] {t['task_content']}")

    print("\n  Test 4: Finance inbox")
    r = requests.get(f"{FINANCE}/api/v1/finance/inbox?limit=10")
    print(f"  Status: {r.status_code}")
    print(f"  Total: {r.json().get('total')}")

    print("\n  Test 5: Finance payments")
    r = requests.get(f"{FINANCE}/api/v1/finance/payments?limit=10")
    print(f"  Status: {r.status_code}")
    print(f"  Total: {r.json().get('total')}")

    print("\n  Test 6: Finance ledger")
    r = requests.get(f"{FINANCE}/api/v1/finance/ledger?limit=10")
    print(f"  Status: {r.status_code}")
    print(f"  Total: {r.json().get('total')}")

    print("\n  Test 7: Bitable webhook (simulate feishu)")
    r = requests.post(f"{PROCUREMENT}/api/v1/procurement/bitable/webhook", json={
        "fields": {
            "任务内容": "减少玫瑰身体乳库存100件",
            "任务类型": "库存调整",
            "优先级": "普通"
        },
        "record_ids": ["rec_test_001"]
    })
    print(f"  Status: {r.status_code}")
    print(f"  Result: {r.json()}")

    print("\n" + "=" * 50)
    print("All tests completed!")

if __name__ == "__main__":
    test()

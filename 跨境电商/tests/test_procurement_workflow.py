"""
采购工作流全流程 API 测试脚本
──────────────────────────────────────────
测试 n8n 工作流中每个节点的 API 端点
运行方式: python tests/test_procurement_workflow.py
前提: 采购Agent已启动在 localhost:9002
"""

import httpx
import json
import sys

BASE_URL = "http://localhost:9002"
PASS = "✓"
FAIL = "✗"
results = []


def log(name: str, ok: bool, detail: str = ""):
    status = PASS if ok else FAIL
    results.append((name, ok, detail))
    print(f"  {status} {name}" + (f" — {detail}" if detail else ""))


def test_health():
    """测试1: 健康检查"""
    print("\n═══ 1. 健康检查 ═══")
    try:
        r = httpx.get(f"{BASE_URL}/health", timeout=5)
        data = r.json()
        ok = data.get("status") == "ok"
        log("GET /health", ok, f"status={data.get('status')}")
    except Exception as e:
        log("GET /health", False, f"连接失败: {e}")
        print("\n⚠ 采购Agent未启动，请先运行: python agents/采购Agent/main.py")
        sys.exit(1)


def test_query_inventory():
    """测试2: 库存查询（工作流第1步）"""
    print("\n═══ 2. 查询本地仓库库存 (query-inventory) ═══")

    # 2a: 全品类老品查询
    r = httpx.post(f"{BASE_URL}/api/v1/n8n/webhook/query-inventory", json={
        "category_list": [],
        "goods_type": "old",
        "safety_stock_days": 7
    }, timeout=10)
    data = r.json()
    sku_list = data["data"]["sku_list"]
    log("全品类老品查询", r.status_code == 200 and len(sku_list) > 0,
        f"返回 {len(sku_list)} 条需补货SKU")

    # 2b: 按品类筛选
    r = httpx.post(f"{BASE_URL}/api/v1/n8n/webhook/query-inventory", json={
        "category_list": ["护肤品"],
        "goods_type": "old",
        "safety_stock_days": 7
    }, timeout=10)
    data = r.json()
    skincare_list = data["data"]["sku_list"]
    log("护肤品类查询", r.status_code == 200,
        f"返回 {len(skincare_list)} 条")

    # 2c: 新品查询
    r = httpx.post(f"{BASE_URL}/api/v1/n8n/webhook/query-inventory", json={
        "category_list": [],
        "goods_type": "new",
        "safety_stock_days": 14
    }, timeout=10)
    data = r.json()
    new_list = data["data"]["sku_list"]
    log("新品查询", r.status_code == 200,
        f"返回 {len(new_list)} 条新品需备货")

    return sku_list


def test_ai_analysis(sku_list):
    """测试3: AI智能分析（工作流第2步）"""
    print("\n═══ 3. AI智能分析 (ai-analysis) ═══")

    if not sku_list:
        log("AI分析", False, "无库存数据可分析")
        return []

    r = httpx.post(f"{BASE_URL}/api/v1/n8n/webhook/ai-analysis", json={
        "sku_list": sku_list,
        "business_type": "restock",
        "safety_stock_days": 7
    }, timeout=10)
    data = r.json()
    suggestions = data["data"]["suggestions"]
    log("AI分析", r.status_code == 200 and len(suggestions) > 0,
        f"生成 {len(suggestions)} 条补货建议")

    # 展示建议详情
    for s in suggestions[:3]:
        print(f"    📦 {s['sku']} | 库存{s['current_stock']}件 → 建议补 {s['suggested_quantity']}件 | 规则: {s.get('applied_rule','N/A')}")
    if len(suggestions) > 3:
        print(f"    ... 还有 {len(suggestions)-3} 条")

    return suggestions


def test_create_review(suggestions):
    """测试4: 创建人工审核（工作流第3步）"""
    print("\n═══ 4. 创建人工审核 (create-review) ═══")

    if not suggestions:
        log("创建审核", False, "无建议数据")
        return None

    r = httpx.post(f"{BASE_URL}/api/v1/n8n/webhook/create-review", json={
        "suggestions": suggestions,
        "trigger_type": "manual",
        "workflow_run_id": "TEST-RUN-001"
    }, timeout=10)
    data = r.json()
    review_id = data["data"]["review_id"]
    log("创建审核", r.status_code == 200 and review_id,
        f"review_id={review_id}, {data['data']['suggestion_count']}条建议")

    # 验证审核详情
    r2 = httpx.get(f"{BASE_URL}/api/v1/procurement/review/detail/{review_id}", timeout=5)
    detail = r2.json()
    if detail.get("code") == 200 and detail.get("data"):
        items = detail["data"].get("items", [])
        log("审核详情查询", True, f"含{len(items)}条明细")
    else:
        log("审核详情查询", False, str(detail))

    return review_id


def test_review_callback_approve(review_id, suggestions):
    """测试5a: 审核通过回调（模拟采购负责人操作）"""
    print("\n═══ 5a. 审核通过回调 (review-callback → approved) ═══")

    if not review_id:
        log("审核通过", False, "无review_id")
        return

    # 模拟：采购负责人修改了部分数量
    modifications = {}
    for s in suggestions:
        modifications[s["sku"]] = s["suggested_quantity"]  # 保持AI建议量

    # 修改第一个SKU的数量（模拟人工调整）
    if suggestions:
        first_sku = suggestions[0]["sku"]
        modifications[first_sku] = max(50, suggestions[0]["suggested_quantity"] - 50)

    r = httpx.post(f"{BASE_URL}/api/v1/n8n/webhook/review-callback", json={
        "review_id": review_id,
        "status": "approved",
        "approver": "陈总",
        "modifications": modifications,
        "comment": "审批通过，第一个SKU量已调整"
    }, timeout=10)
    data = r.json()
    log("审核通过回调", r.status_code == 200 and data["data"]["status"] == "approved",
        f"审批人={data['data']['approver']}")


def test_review_callback_reject(suggestions):
    """测试5b: 审核拒绝回调（新建一条审核再拒绝）"""
    print("\n═══ 5b. 审核拒绝回调 (review-callback → rejected) ═══")

    if not suggestions:
        log("审核拒绝", False, "无建议数据")
        return

    # 先创建一条新审核
    r = httpx.post(f"{BASE_URL}/api/v1/n8n/webhook/create-review", json={
        "suggestions": suggestions[:2],
        "trigger_type": "manual",
        "workflow_run_id": "TEST-RUN-REJECT"
    }, timeout=10)
    reject_review_id = r.json()["data"]["review_id"]

    # 拒绝
    r = httpx.post(f"{BASE_URL}/api/v1/n8n/webhook/review-callback", json={
        "review_id": reject_review_id,
        "status": "rejected",
        "approver": "陈总",
        "modifications": {},
        "comment": "预算不足，暂缓采购"
    }, timeout=10)
    data = r.json()
    log("审核拒绝回调", r.status_code == 200 and data["data"]["status"] == "rejected",
        f"拒绝原因: {data['data']['comment']}")


def test_write_record(review_id, suggestions):
    """测试6: 写入采购记录（工作流审批通过后）"""
    print("\n═══ 6. 写入采购记录 (write-record) ═══")

    if not suggestions:
        log("写入记录", False, "无建议数据")
        return []

    # 构建记录数据（从审核明细）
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

    r = httpx.post(f"{BASE_URL}/api/v1/n8n/webhook/write-record", json={
        "records": records,
        "review_id": review_id or "",
        "source": "工作流自动生成",
        "trigger_type": "schedule"
    }, timeout=10)
    data = r.json()
    record_ids = data["data"]["record_ids"]
    log("写入采购记录", r.status_code == 200 and len(record_ids) > 0,
        f"写入 {len(record_ids)} 条: {record_ids}")

    return record_ids


def test_notify(record_ids):
    """测试7: 消息推送通知（工作流最后一步）"""
    print("\n═══ 7. 飞书消息推送 (notify) ═══")

    r = httpx.post(f"{BASE_URL}/api/v1/n8n/webhook/notify", json={
        "recipients": ["procurement_manager", "warehouse_manager"],
        "message": "新采购申请已审批通过，请及时跟进供应商发货",
        "record_ids": record_ids,
        "urgency": "normal"
    }, timeout=10)
    data = r.json()
    log("消息推送", r.status_code == 200,
        f"message_id={data['data']['message_id']}")


def test_review_api():
    """测试8: 审核管理 API（前端直接调用）"""
    print("\n═══ 8. 审核管理 API ═══")

    # 查询待审核列表
    r = httpx.get(f"{BASE_URL}/api/v1/procurement/review/list?status=all", timeout=5)
    data = r.json()
    log("查询全部审核", r.status_code == 200,
        f"共 {data.get('total', 0)} 条")

    # 查询待审核
    r = httpx.get(f"{BASE_URL}/api/v1/procurement/review/list?status=pending", timeout=5)
    data = r.json()
    pending = data.get("data", [])
    log("查询待审核", r.status_code == 200,
        f"待审核 {len(pending)} 条")


def test_inventory_api():
    """测试9: 库存管理 API"""
    print("\n═══ 9. 库存管理 API ═══")

    # 查询库存列表
    r = httpx.get(f"{BASE_URL}/api/v1/procurement/inventory", timeout=5)
    data = r.json()
    items = data.get("data", [])
    log("库存列表", r.status_code == 200 and len(items) > 0,
        f"共 {len(items)} 条")

    # 按SKU搜索
    r = httpx.get(f"{BASE_URL}/api/v1/procurement/inventory?sku=TONER", timeout=5)
    data = r.json()
    log("SKU搜索(TONER)", r.status_code == 200,
        f"匹配 {len(data.get('data', []))} 条")


def test_feishu_manual_trigger():
    """测试10: 模拟飞书表单手动触发工作流"""
    print("\n═══ 10. 飞书表单手动触发说明 ═══")
    print("    飞书表单触发工作流时，POST 到 n8n Webhook URL:")
    print("    URL: http://localhost:5678/webhook/procurement/manual-trigger")
    print("    Body JSON 格式:")
    print("    " + json.dumps({
        "category_list": ["护肤品", "面膜"],
        "goods_type": "old",
        "safety_stock_days": 7,
        "business_type": "restock",
        "trigger_type": "manual"
    }, ensure_ascii=False, indent=6))
    print()
    print("    飞书多维表格配置（write-record 双写目标）：")
    print("    - 表格名称: 采购管理台账")
    print("    - 字段: 记录ID, SKU, 商品名, 品类, 采购量, 单价, 总额, 供应商, 仓库, 审批状态, 创建时间")
    log("飞书触发说明", True, "JSON格式已输出")


def print_summary():
    """打印测试汇总"""
    print("\n" + "=" * 60)
    print("测试汇总")
    print("=" * 60)
    total = len(results)
    passed = sum(1 for _, ok, _ in results if ok)
    failed = total - passed
    print(f"  总计: {total} | 通过: {passed} | 失败: {failed}")
    print()
    if failed > 0:
        print("失败项:")
        for name, ok, detail in results:
            if not ok:
                print(f"  {FAIL} {name}: {detail}")
    else:
        print("🎉 所有测试通过！")
    print("=" * 60)


if __name__ == "__main__":
    print("采购工作流全流程 API 测试")
    print(f"目标: {BASE_URL}")
    print("=" * 60)

    # 1. 健康检查
    test_health()

    # 2. 库存查询
    sku_list = test_query_inventory()

    # 3. AI分析
    suggestions = test_ai_analysis(sku_list)

    # 4. 创建审核
    review_id = test_create_review(suggestions)

    # 5a. 审核通过
    test_review_callback_approve(review_id, suggestions)

    # 5b. 审核拒绝
    test_review_callback_reject(suggestions)

    # 6. 写入采购记录
    record_ids = test_write_record(review_id, suggestions)

    # 7. 消息推送
    test_notify(record_ids)

    # 8. 审核管理API
    test_review_api()

    # 9. 库存管理API
    test_inventory_api()

    # 10. 飞书触发说明
    test_feishu_manual_trigger()

    # 汇总
    print_summary()

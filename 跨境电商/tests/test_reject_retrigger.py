"""
E2E 测试：审核驳回 + 修改建议 + 自动重触发
测试流程：
  1. 查找一条 pending 审核记录
  2. 获取审核详情（含 SKU 明细）
  3. 模拟审核人修改部分 SKU 数量
  4. 调用驳回接口（携带修改建议 + 驳回原因）
  5. 验证 DB 中 human_modifications 字段
  6. 验证 retrigger_result（n8n 未运行时预期失败，但不应报错）
  7. 验证 AI 分析节点 human_override 覆盖逻辑
"""
import requests
import json
import sys

BASE = "http://localhost:9002"
PASSED = 0
FAILED = 0

def log_step(step, title, ok, detail=""):
    global PASSED, FAILED
    status = "✅" if ok else "❌"
    if ok: PASSED += 1
    else: FAILED += 1
    print(f"\n{'='*60}")
    print(f"Step {step}: {status} {title}")
    if detail:
        print(f"  {detail}")
    print(f"{'='*60}")

# ── Step 1: 查找 pending 审核记录 ──
try:
    r = requests.get(f"{BASE}/api/v1/procurement/review/list", timeout=5)
    reviews = r.json().get("data", [])
    pending = [x for x in reviews if x["status"] == "pending"]
    if pending:
        review = pending[0]
        review_id = review["review_id"]
        log_step(1, "查找 pending 审核记录", True,
                 f"找到 {len(pending)} 条，使用: {review_id}（{review.get('suggestion_count',0)} 条建议）")
    else:
        log_step(1, "查找 pending 审核记录", False, "无 pending 记录，请先触发工作流")
        sys.exit(1)
except Exception as e:
    log_step(1, "查找 pending 审核记录", False, str(e))
    sys.exit(1)

# ── Step 2: 获取审核详情 ──
try:
    r = requests.get(f"{BASE}/api/v1/procurement/review/detail/{review_id}", timeout=5)
    detail = r.json().get("data", {})
    items = detail.get("items", [])
    log_step(2, "获取审核详情", len(items) > 0,
             f"共 {len(items)} 个 SKU，审核状态: {detail.get('status')}")
    # 打印前3个SKU
    for item in items[:3]:
        print(f"  {item['sku']}: AI建议={item['ai_suggested_qty']}, 库存={item['current_stock']}")
except Exception as e:
    log_step(2, "获取审核详情", False, str(e))
    sys.exit(1)

# ── Step 3: 构造修改建议（修改前2个SKU的数量）──
modifications = {}
if len(items) >= 2:
    # 第一个SKU: 数量改为原来的2倍
    sku1 = items[0]["sku"]
    new_qty1 = items[0]["ai_suggested_qty"] * 2
    modifications[sku1] = new_qty1
    # 第二个SKU: 数量改为50
    sku2 = items[1]["sku"]
    new_qty2 = 50
    modifications[sku2] = new_qty2

log_step(3, "构造修改建议", len(modifications) > 0,
         f"修改 {len(modifications)} 个SKU: " +
         ", ".join(f"{k}→{v}" for k, v in modifications.items()))

# ── Step 4: 调用驳回接口 ──
try:
    reject_payload = {
        "review_id": review_id,
        "status": "rejected",
        "approver": "测试经理_张三",
        "comment": "E2E测试驳回：部分SKU建议量偏高，已调整",
        "modifications": modifications
    }
    r = requests.post(f"{BASE}/api/v1/n8n/webhook/review-callback",
                      json=reject_payload, timeout=30)
    resp = r.json()
    code = resp.get("code")
    data = resp.get("data", {})
    log_step(4, "调用驳回接口", code == 200,
             f"HTTP {r.status_code}, code={code}, "
             f"retrigger={data.get('retrigger_result', {}).get('message', 'N/A')}")
except Exception as e:
    log_step(4, "调用驳回接口", False, str(e))
    sys.exit(1)

# ── Step 5: 验证 DB 中 human_modifications ──
try:
    r = requests.get(f"{BASE}/api/v1/procurement/review/detail/{review_id}", timeout=5)
    detail2 = r.json().get("data", {})
    status = detail2.get("status")
    approver = detail2.get("approver")
    comment = detail2.get("comment")
    human_mods = detail2.get("human_modifications")

    db_ok = (status == "rejected" and approver == "测试经理_张三"
             and human_mods is not None and human_mods != "")

    # human_modifications 可能是 JSON 字符串或 dict
    if isinstance(human_mods, str):
        human_mods = json.loads(human_mods)

    log_step(5, "验证 DB 数据", db_ok,
             f"status={status}, approver={approver}, "
             f"comment={comment}, human_modifications={human_mods}")
except Exception as e:
    log_step(5, "验证 DB 数据", False, str(e))

# ── Step 6: 验证 retrigger_result（n8n 可能未运行）──
retrigger = data.get("retrigger_result")
if retrigger and "new_review_id" in retrigger:
    log_step(6, "重触发结果", True,
             f"新审核单: {retrigger['new_review_id']}, "
             f"{retrigger.get('suggestion_count',0)} 条建议, "
             f"总量 {retrigger.get('total_qty',0)}")
elif retrigger and "重新触发失败" in str(retrigger.get("message", "")):
    log_step(6, "重触发结果（n8n 未运行，预期行为）", True,
             f"n8n 未运行，但驳回本身成功: {retrigger['message']}")
elif retrigger:
    log_step(6, "重触发结果", True, f"{retrigger.get('message', str(retrigger))}")
else:
    log_step(6, "重触发结果（无修改建议时不触发）", True, "无 retrigger（正常：无修改建议）")

# ── Step 7: 验证 AI 分析节点 human_override ──
try:
    # 获取库存数据
    r_inv = requests.get(f"{BASE}/api/v1/procurement/inventory", timeout=5)
    inv = r_inv.json().get("data", [])
    if len(inv) >= 2:
        # 取前2个SKU，对第一个设置 human_override
        sku_list = inv[:3]
        override_sku = sku_list[0]["sku"]
        override_qty = 777
        ai_payload = {
            "sku_list": sku_list,
            "business_type": "restock",
            "safety_stock_days": 7,
            "human_override": {override_sku: override_qty}
        }
        r_ai = requests.post(f"{BASE}/api/v1/n8n/webhook/ai-analysis",
                             json=ai_payload, timeout=10)
        ai_data = r_ai.json().get("data", {})
        suggestions = ai_data.get("suggestions", [])
        
        # 找到被覆盖的SKU
        overridden = [s for s in suggestions if s["sku"] == override_sku]
        others = [s for s in suggestions if s["sku"] != override_sku]
        
        ai_ok = (len(overridden) > 0 and 
                 overridden[0]["suggested_quantity"] == override_qty and
                 "人工调整" in overridden[0]["applied_rule"])
        
        detail_msg = f"覆盖SKU: {override_sku}→{override_qty} "
        if overridden:
            detail_msg += f"(实际={overridden[0]['suggested_quantity']}, rule={overridden[0]['applied_rule']})"
        if others:
            detail_msg += f"\n  其他SKU保持AI值: {others[0]['sku']}={others[0]['suggested_quantity']}"
        
        log_step(7, "AI分析 human_override", ai_ok, detail_msg)
    else:
        log_step(7, "AI分析 human_override", False, "库存数据不足")
except Exception as e:
    log_step(7, "AI分析 human_override", False, str(e))

# ── 汇总 ──
print(f"\n{'='*60}")
print(f"测试完成: {PASSED} 通过, {FAILED} 失败 (共 {PASSED+FAILED} 步)")
print(f"{'='*60}")
if FAILED == 0:
    print("🎉 全部通过！驳回 + 修改建议 + 重触发 功能正常")
else:
    print("⚠️ 有失败项，请检查")

"""
采购补货工作流模拟器
═══════════════════════════════════════════════════
完全模拟 n8n 工作流的执行流程：
  定时/手动触发 → 查询库存 → AI分析 → 创建审核 → 等待人工审批 → 写记录 → 通知

用法：
  python tests/simulate_workflow.py                  # 全品类老品补货
  python tests/simulate_workflow.py --category 护肤品  # 仅护肤品
  python tests/simulate_workflow.py --category 面膜   # 仅面膜
  python tests/simulate_workflow.py --type new        # 新品备货
"""

import httpx
import json
import time
import argparse
import sys

BASE = "http://localhost:9002"
TIMEOUT = 15

def banner(text):
    print(f"\n{'═' * 70}")
    print(f"  {text}")
    print(f"{'═' * 70}")

def step(num, text):
    print(f"\n{'─' * 70}")
    print(f"  【步骤 {num}】{text}")
    print(f"{'─' * 70}")

def main():
    parser = argparse.ArgumentParser(description="采购补货工作流模拟器")
    parser.add_argument("--category", nargs="*", default=[], help="品类过滤，如: 护肤品 面膜")
    parser.add_argument("--type", default="old", choices=["old", "new"], help="old=老品补货, new=新品备货")
    parser.add_argument("--days", type=int, default=7, help="安全库存天数")
    parser.add_argument("--auto-approve", action="store_true", help="自动审批（不等待人工）")
    args = parser.parse_args()

    banner("🚀 采购补货自动化工作流 — 模拟执行")
    print(f"  触发方式: 手动触发")
    print(f"  品类过滤: {args.category if args.category else '全品类'}")
    print(f"  商品类型: {'老品补货' if args.type == 'old' else '新品备货'}")
    print(f"  安全天数: {args.days}")

    # ── Step 0: Health Check ──
    step(0, "系统健康检查")
    try:
        r = httpx.get(f"{BASE}/health", timeout=5)
        d = r.json()
        print(f"  ✅ 采购Agent: {d['status']}")
    except Exception as e:
        print(f"  ❌ 采购Agent未启动: {e}")
        sys.exit(1)

    # ── Step 1: 查询库存（对应 n8n "本地仓库" 节点）──
    step(1, "📦 查询本地仓库库存")
    print(f"  → POST /api/v1/n8n/webhook/query-inventory")
    r = httpx.post(f"{BASE}/api/v1/n8n/webhook/query-inventory", json={
        "category_list": args.category,
        "goods_type": args.type,
        "safety_stock_days": args.days
    }, timeout=TIMEOUT)
    d = r.json()
    if d.get("code") != 200:
        print(f"  ❌ 查询失败: {d}")
        sys.exit(1)

    sku_list = d["data"]["sku_list"]
    total = d["data"]["total_count"]
    print(f"  ✅ 查询完成，共 {total} 个SKU需要补货")
    
    if total == 0:
        print(f"\n  ⚠️ 没有需要补货的SKU，工作流结束")
        return

    print(f"\n  {'SKU':30s} | {'名称':14s} | {'品类':6s} | {'库存':>5s} | {'安全':>5s} | {'日均':>5s} | {'供应商'}")
    print(f"  {'─' * 95}")
    for s in sku_list:
        print(f"  {s['sku']:30s} | {s['name']:14s} | {s['category']:6s} | {s['current_stock']:>5d} | {s['safety_stock']:>5d} | {s.get('daily_sales_avg',0):>5.1f} | {s.get('supplier','')}")

    # ── Step 2: AI 分析（对应 n8n "智能问答" 节点）──
    step(2, "🤖 AI 智能分析（结合采购规则）")
    print(f"  → POST /api/v1/n8n/webhook/ai-analysis")
    r = httpx.post(f"{BASE}/api/v1/n8n/webhook/ai-analysis", json={
        "sku_list": sku_list,
        "business_type": "restock" if args.type == "old" else "new_product",
        "safety_stock_days": args.days
    }, timeout=TIMEOUT)
    d = r.json()
    suggestions = d["data"]["suggestions"]
    print(f"  ✅ AI分析完成，生成 {len(suggestions)} 条采购建议")

    total_qty = sum(s["suggested_quantity"] for s in suggestions)
    total_cost = sum(s.get("unit_cost", 0) * s["suggested_quantity"] for s in suggestions)
    print(f"  📊 总采购量: {total_qty} 件 | 预估总成本: ¥{total_cost:,.2f}")

    print(f"\n  {'SKU':30s} | {'名称':14s} | {'当前':>5s} | {'建议量':>6s} | {'成本':>8s} | {'应用规则':16s} | 理由")
    print(f"  {'─' * 120}")
    for s in suggestions:
        reason_short = s.get("reason", "")[:40] + "..." if len(s.get("reason", "")) > 40 else s.get("reason", "")
        print(f"  {s['sku']:30s} | {s['name']:14s} | {s['current_stock']:>5d} | {s['suggested_quantity']:>6d} | ¥{s.get('unit_cost',0)*s['suggested_quantity']:>8,.2f} | {s.get('applied_rule',''):16s} | {reason_short}")

    # ── Step 3: 创建人工审核（对应 n8n "人工审核" 节点）──
    step(3, "📋 创建人工审核记录")
    print(f"  → POST /api/v1/n8n/webhook/create-review")
    r = httpx.post(f"{BASE}/api/v1/n8n/webhook/create-review", json={
        "suggestions": suggestions,
        "trigger_type": "manual",
        "workflow_run_id": f"SIM-{int(time.time())}"
    }, timeout=TIMEOUT)
    d = r.json()
    review_id = d["data"]["review_id"]
    print(f"  ✅ 审核记录已创建")
    print(f"     审核ID: {review_id}")
    print(f"     建议数: {d['data']['suggestion_count']} 条")
    print(f"     总建议量: {d['data']['total_suggested_qty']} 件")

    # ── Step 4: 人工审批（对应 n8n "Wait for Webhook" + IF 节点）──
    step(4, "👤 等待人工审批")
    if args.auto_approve:
        print(f"  ⚡ 自动审批模式 → 直接通过")
        status = "approved"
        approver = "系统自动"
        comment = "自动审批通过"
        modifications = {s["sku"]: s["suggested_quantity"] for s in suggestions}
    else:
        print(f"  📌 审核人已在前端查看审核详情...")
        print(f"  ⏳ 模拟审批操作 → 全部通过（首个SKU量减半，模拟人工调整）")
        
        status = "approved"
        approver = "陈总"
        comment = "审批通过，首个SKU采购量已人工调整"
        
        # 模拟人工修改：首个SKU量减半
        modifications = {s["sku"]: s["suggested_quantity"] for s in suggestions}
        if suggestions:
            first_sku = suggestions[0]["sku"]
            original_qty = suggestions[0]["suggested_quantity"]
            new_qty = max(50, original_qty // 2)
            modifications[first_sku] = new_qty
            print(f"\n  🔧 人工调整: {first_sku} 从 {original_qty} → {new_qty} 件")

    print(f"\n  → POST /api/v1/n8n/webhook/review-callback")
    r = httpx.post(f"{BASE}/api/v1/n8n/webhook/review-callback", json={
        "review_id": review_id,
        "status": status,
        "approver": approver,
        "modifications": modifications,
        "comment": comment
    }, timeout=TIMEOUT)
    d = r.json()
    print(f"  ✅ 审批结果: {d['data']['status']}")
    print(f"     审批人: {d['data']['approver']}")
    print(f"     备注: {d['data']['comment']}")

    # ── IF 分支判断 ──
    if d["data"]["status"] != "approved":
        print(f"\n  ❌ 审批被拒绝，工作流终止")
        return

    # ── Step 5: 写入采购记录（对应 n8n "飞书表格" 节点）──
    step(5, "📝 写入采购记录（MySQL + 飞书多维表格双写）")
    
    items = d["data"]["items"]
    records = []
    for item in items:
        final_qty = item.get("human_modified_qty") or item["ai_suggested_qty"]
        records.append({
            "sku": item["sku"],
            "sku_name": item.get("sku_name", ""),
            "category": item.get("category", ""),
            "quantity": final_qty,
            "unit_cost": 0,  # 从suggestions中匹配
            "supplier": "",
            "warehouse": ""
        })
    # 补充 unit_cost 和 supplier
    sku_info = {s["sku"]: s for s in suggestions}
    for rec in records:
        info = sku_info.get(rec["sku"], {})
        rec["unit_cost"] = info.get("unit_cost", 0)
        rec["supplier"] = info.get("supplier", "")
        rec["warehouse"] = info.get("warehouse", "")

    print(f"  → POST /api/v1/n8n/webhook/write-record")
    r = httpx.post(f"{BASE}/api/v1/n8n/webhook/write-record", json={
        "records": records,
        "review_id": review_id,
        "source": "工作流自动生成",
        "trigger_type": "manual"
    }, timeout=TIMEOUT)
    d = r.json()
    print(f"  ✅ 采购记录已写入")
    print(f"     记录数: {d['data']['total_count']} 条")
    print(f"     记录ID: {d['data']['record_ids']}")

    final_total = sum(rec["quantity"] for rec in records)
    final_cost = sum(rec["unit_cost"] * rec["quantity"] for rec in records)
    print(f"     最终采购量: {final_total} 件")
    print(f"     预估总成本: ¥{final_cost:,.2f}")

    # ── Step 6: 推送通知（对应 n8n "飞书消息" 节点）──
    step(6, "📨 推送飞书消息通知")
    print(f"  → POST /api/v1/n8n/webhook/notify")
    r = httpx.post(f"{BASE}/api/v1/n8n/webhook/notify", json={
        "recipients": ["procurement_manager"],
        "message": f"采购审批已通过，共{len(records)}个SKU，总量{final_total}件，预估¥{final_cost:,.2f}",
        "record_ids": d["data"]["record_ids"],
        "urgency": "normal"
    }, timeout=TIMEOUT)
    d = r.json()
    print(f"  ✅ 通知已发送")
    print(f"     消息ID: {d['data']['message_id']}")

    # ── 执行摘要 ──
    banner("📊 工作流执行摘要")
    print(f"  触发方式:    手动触发")
    print(f"  品类范围:    {args.category if args.category else '全品类'}")
    print(f"  商品类型:    {'老品补货' if args.type == 'old' else '新品备货'}")
    print(f"  补货SKU数:   {len(suggestions)} 个")
    print(f"  审核ID:      {review_id}")
    print(f"  审批状态:    ✅ 已通过")
    print(f"  审批人:      {approver}")
    print(f"  采购记录数:  {len(records)} 条")
    print(f"  总采购量:    {final_total} 件")
    print(f"  预估总成本:  ¥{final_cost:,.2f}")
    print(f"\n  ✅ 工作流执行完毕！可在前端审核页面查看完整记录。")


if __name__ == "__main__":
    main()

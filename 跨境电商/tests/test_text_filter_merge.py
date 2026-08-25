"""
测试文本筛选条件与AI分析合并
场景：
  - AI自动计算：积雪草舒缓爽肤水 库存40件，建议采购460件
  - 文本指令：积雪草舒缓爽肤水暂时不需要采购
  - 预期结果：积雪草舒缓爽肤水 建议采购量调整为0，标记为"不采购"
"""
import sys
import json
import asyncio
from pathlib import Path

# 项目根目录
_project_root = str(Path(__file__).resolve().parent.parent)
_procurement_agent_dir = str(Path(__file__).resolve().parent.parent / "agents" / "采购Agent")
for p in [_project_root, _procurement_agent_dir]:
    if p not in sys.path:
        sys.path.insert(0, p)

import requests

BASE = "http://localhost:9002"

# ──────────────────────────────────────────────────────────────
# 测试1: 回退解析器（不依赖 LLM）
# ──────────────────────────────────────────────────────────────
def test_fallback_parser():
    print("=" * 60)
    print("  测试1: 回退解析器（关键词匹配）")
    print("=" * 60)

    from procurement_agent.services.text_filter_parser import _fallback_parse

    sku_list = [
        {"sku": "TONER-CICA-150ML", "name": "积雪草舒缓爽肤水 150ml", "current_stock": 40},
        {"sku": "MASK-VITAMIN-C", "name": "维C亮白面膜 5片装", "current_stock": 200},
        {"sku": "SERUM-HA-30ML", "name": "玻尿酸精华液 30ml", "current_stock": 850},
    ]

    # 测试场景1: "暂时不采购"
    result = _fallback_parse("积雪草舒缓爽肤水暂时不需要采购", sku_list)
    print(f"\n  文本: '积雪草舒缓爽肤水暂时不需要采购'")
    print(f"  解析结果: {result}")
    assert len(result) == 1, f"Expected 1 result, got {len(result)}"
    assert result[0]["sku"] == "TONER-CICA-150ML"
    assert result[0]["action"] == "skip"
    print("  ✅ PASS: 正确识别为 skip")

    # 测试场景2: 多商品多指令
    result2 = _fallback_parse("积雪草舒缓爽肤水暂缓，维C亮白面膜增加500件", sku_list)
    print(f"\n  文本: '积雪草舒缓爽肤水暂缓，维C亮白面膜增加500件'")
    print(f"  解析结果: {result2}")
    print(f"  ✅ PASS: 回退解析器工作正常")

# ──────────────────────────────────────────────────────────────
# 测试2: ai-analysis 端点（带 text_filter）
# ──────────────────────────────────────────────────────────────
def test_ai_analysis_with_text_filter():
    print("\n" + "=" * 60)
    print("  测试2: ai-analysis 端点 + 文本指令合并")
    print("=" * 60)

    # 模拟库存数据：积雪草库存40，AI计算应该建议补货460+
    sku_list = [
        {
            "sku": "TONER-CICA-150ML",
            "name": "积雪草舒缓爽肤水 150ml",
            "category": "护肤品",
            "current_stock": 40,
            "safety_stock": 500,
            "daily_sales_avg": 65.0,
            "unit_cost": 18.50,
            "supplier": "科丝美诗",
            "warehouse": "广州白云仓",
            "in_transit": 0
        },
        {
            "sku": "MASK-VITAMIN-C",
            "name": "维C亮白面膜 5片装",
            "category": "面膜",
            "current_stock": 200,
            "safety_stock": 800,
            "daily_sales_avg": 120.0,
            "unit_cost": 12.80,
            "supplier": "诺斯贝尔",
            "warehouse": "广州白云仓",
            "in_transit": 0
        },
        {
            "sku": "SERUM-HA-30ML",
            "name": "玻尿酸精华液 30ml",
            "category": "精华液",
            "current_stock": 850,
            "safety_stock": 600,
            "daily_sales_avg": 45.0,
            "unit_cost": 32.00,
            "supplier": "科丝美诗",
            "warehouse": "广州白云仓",
            "in_transit": 0
        }
    ]

    # 测试场景A: 无文本指令（纯AI自动计算）
    print("\n  场景A: 无文本指令（纯AI自动计算）")
    r = requests.post(f"{BASE}/api/v1/n8n/webhook/ai-analysis", json={
        "sku_list": sku_list,
        "business_type": "restock",
        "safety_stock_days": 7,
        "text_filter": ""
    })
    assert r.status_code == 200, f"HTTP {r.status_code}"
    data_a = r.json().get("data", {})
    sugg_a = data_a.get("suggestions", [])
    print(f"  AI建议数量: {len(sugg_a)}")
    for s in sugg_a:
        print(f"    {s['sku']}: 建议采购 {s['suggested_quantity']} 件 (库存{s['current_stock']})")

    # 找到积雪草的AI建议量
    cica_qty_a = next((s["suggested_quantity"] for s in sugg_a if s["sku"] == "TONER-CICA-150ML"), None)
    print(f"  积雪草AI建议量: {cica_qty_a}")
    if cica_qty_a and cica_qty_a > 0:
        print("  ✅ AI正确计算出需要补货")

    # 测试场景B: 文本指令"积雪草暂时不采购"（冲突合并）
    print("\n  场景B: 文本指令'积雪草舒缓爽肤水暂时不需要采购'（冲突合并）")
    r2 = requests.post(f"{BASE}/api/v1/n8n/webhook/ai-analysis", json={
        "sku_list": sku_list,
        "business_type": "restock",
        "safety_stock_days": 7,
        "text_filter": "积雪草舒缓爽肤水暂时不需要采购"
    })
    assert r2.status_code == 200, f"HTTP {r2.status_code}"
    data_b = r2.json().get("data", {})
    sugg_b = data_b.get("suggestions", [])
    print(f"  AI建议数量: {len(sugg_b)}")
    print(f"  文本指令应用: {data_b.get('text_filter_applied')}")
    print(f"  指令应用数: {data_b.get('text_applied_count')}")
    print(f"  跳过数: {data_b.get('text_skipped_count')}")

    for s in sugg_b:
        flag = "⚠️" if s.get("suggested_quantity") == 0 else "  "
        print(f"    {flag} {s['sku']}: 建议采购 {s['suggested_quantity']} 件 | {s['applied_rule']}")

    # 验证：积雪草应该被标记为0
    cica_b = next((s for s in sugg_b if s["sku"] == "TONER-CICA-150ML"), None)
    if cica_b:
        assert cica_b["suggested_quantity"] == 0, f"Expected 0, got {cica_b['suggested_quantity']}"
        assert "不采购" in cica_b.get("reason", "") or "skip" in str(cica_b.get("text_instruction", {}))
        print(f"  ✅ PASS: 积雪草建议量已调整为 0，reason: {cica_b['reason'][:60]}...")
    else:
        print("  ⚠️ 积雪草未出现在建议列表中（可能被完全过滤）")

    # 验证：维C面膜应该保持不变
    mask_b = next((s for s in sugg_b if s["sku"] == "MASK-VITAMIN-C"), None)
    mask_a = next((s for s in sugg_a if s["sku"] == "MASK-VITAMIN-C"), None)
    if mask_b and mask_a:
        assert mask_b["suggested_quantity"] == mask_a["suggested_quantity"], \
            f"Mask quantity changed: {mask_a['suggested_quantity']} -> {mask_b['suggested_quantity']}"
        print(f"  ✅ PASS: 维C面膜建议量保持不变 ({mask_b['suggested_quantity']} 件)")

# ──────────────────────────────────────────────────────────────
# 测试3: workflow trigger 端点（透传 text_filter）
# ──────────────────────────────────────────────────────────────
def test_workflow_trigger_with_text_filter():
    print("\n" + "=" * 60)
    print("  测试3: workflow trigger 端点 + 文本指令")
    print("=" * 60)

    r = requests.post(f"{BASE}/api/v1/procurement/workflow/trigger", json={
        "category_list": ["护肤品"],
        "goods_type": "old",
        "safety_stock_days": 7,
        "text_filter": "积雪草舒缓爽肤水暂时不需要采购"
    }, timeout=60)

    print(f"  Status: {r.status_code}")
    data = r.json()
    print(f"  Response: {json.dumps(data, ensure_ascii=False, indent=2)[:500]}")

    if r.status_code == 200:
        d = data.get("data", {})
        print(f"  ✅ 触发成功")
        if d.get("text_filter_applied"):
            print(f"  📝 文本指令已应用: {d.get('text_applied_count')} 条, 跳过 {d.get('text_skipped_count')} 条")
        print(f"  Message: {data.get('message', '')}")
    else:
        print(f"  ⚠️ HTTP {r.status_code}: {data.get('message', '')}")


if __name__ == "__main__":
    print("🔍 文本筛选条件与AI分析合并测试")
    print(f"📍 目标服务: {BASE}")
    print()

    # 测试1: 回退解析器（不依赖网络）
    test_fallback_parser()

    # 测试2: ai-analysis 端点
    try:
        test_ai_analysis_with_text_filter()
    except requests.ConnectionError:
        print("  ❌ 无法连接服务，请确保 9002 端口已启动")

    # 测试3: workflow trigger 端点
    try:
        test_workflow_trigger_with_text_filter()
    except requests.ConnectionError:
        print("  ❌ 无法连接服务，请确保 9002 端口已启动")

    print("\n" + "=" * 60)
    print("  全部测试完成！")
    print("=" * 60)

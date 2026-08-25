"""测试 text_filter 解析是否能正确处理积雪草指令"""
import sys
sys.path.insert(0, r"d:\跨境电商全域业务智能 Agent")
sys.path.insert(0, r"d:\跨境电商全域业务智能 Agent\agents\采购Agent")

import asyncio
from procurement_agent.services.text_filter_parser import parse_text_filter

# 模拟实际传给 AI 的 text_filter（3条任务拼接）
text_filter = "{{任务内容}}；测试webhook是否通；减少积雪草库存300件（再次更新）"

# 模拟 SKU 列表
sku_list = [
    {"sku": "TONER-CICA-150ML", "name": "积雪草舒缓爽肤水 150ml", "current_stock": 120},
    {"sku": "SERUM-HA-30ML", "name": "玻尿酸精华液 30ml", "current_stock": 850},
    {"sku": "MASK-VITAMIN-C", "name": "维C亮白面膜 5片装", "current_stock": 200},
]

async def main():
    print(f"text_filter: {text_filter}")
    print(f"SKU list: {[s['sku'] for s in sku_list]}")
    print()
    
    result = await parse_text_filter(text_filter, sku_list)
    print(f"解析结果 ({len(result)} 条):")
    for item in result:
        print(f"  SKU: {item['sku']}, Action: {item['action']}, Qty: {item['quantity']}, Reason: {item['reason']}")

asyncio.run(main())

"""手动触发采购补货工作流 — 支持指定品类筛选"""
import requests, json, sys

# 品类参数（命令行传入或默认护肤品）
category = sys.argv[1] if len(sys.argv) > 1 else "护肤品"

print(f"正在触发采购补货工作流，筛选品类: {category}")
try:
    r = requests.post(
        'http://localhost:5678/webhook/procurement/manual-trigger',
        json={"category_list": [category]},
        timeout=60
    )
    print(f"状态码: {r.status_code}")
    if r.status_code == 200:
        data = r.json()
        msg = data.get('message', '')
        print(f"✅ 成功: {msg}")
    else:
        print(f"❌ 失败: {r.text[:300]}")
except Exception as e:
    print(f"❌ 异常: {e}")

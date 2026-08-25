"""测试品类筛选是否生效"""
import requests, json

print("=== 测试品类筛选（护肤品）===")
r = requests.post(
    'http://localhost:9002/api/v1/procurement/workflow/trigger',
    json={'category_list': ['护肤品'], 'goods_type': 'old', 'safety_stock_days': 7},
    timeout=60
)
print(f"Status: {r.status_code}")
d = r.json()
print(f"Message: {d.get('message', '')}")
data = d.get('data', {})
if data.get('review_id'):
    print(f"审核单: {data['review_id']}")
    print(f"建议数: {data.get('item_count', 0)}")
    print(f"总量: {data.get('total_qty', 0)}")

print("\n=== 测试SKU筛选（只选TONER-ROSE-200ML）===")
r2 = requests.post(
    'http://localhost:9002/api/v1/procurement/workflow/trigger',
    json={'sku_list': ['TONER-ROSE-200ML'], 'goods_type': 'old', 'safety_stock_days': 7},
    timeout=60
)
print(f"Status: {r2.status_code}")
d2 = r2.json()
print(f"Message: {d2.get('message', '')}")

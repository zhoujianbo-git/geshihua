import requests, json, time

s = requests.Session()
r = s.post('http://localhost:5678/rest/login', json={'email':'admin@company.com','password':'Admin123!'})
token = s.cookies.get('n8n-auth', '')
headers = {'Cookie': f'n8n-auth={token}', 'browser-id': 'test'}

wf_id = 'rNSEIivr3aC15tmB'

# Load updated workflow
with open(r'd:\跨境电商全域业务智能 Agent\n8n-workflows\采购补货工作流.json', 'r', encoding='utf-8') as f:
    wf_data = json.load(f)

# Update workflow
r2 = requests.patch(f'http://localhost:5678/rest/workflows/{wf_id}', headers=headers, json=wf_data)
print(f'update: {r2.status_code}')
if r2.status_code == 200:
    d = r2.json().get('data', {})
    print(f'  active: {d.get("active")}, nodes: {len(d.get("nodes",[]))}')
else:
    print(r2.text[:300])

# Test webhook directly
print('\nTesting webhook...')
r3 = requests.post('http://localhost:5678/webhook/procurement/manual-trigger', json={
    'category_list': [], 'goods_type': 'old', 'safety_stock_days': 7,
    'human_override': {'TONER-ROSE-200ML': 300},
    'reject_reason': 'test from script', 'source_review_id': 'SCRIPT-TEST'
}, timeout=30)
print(f'webhook status: {r3.status_code}')
print(f'webhook response: {r3.text[:500]}')

# Check DB
time.sleep(2)
import pymysql
conn = pymysql.connect(host='127.0.0.1', user='root', password='123456', database='procurement_db', charset='utf8mb4')
cur = conn.cursor(pymysql.cursors.DictCursor)
cur.execute("SELECT review_id, status, total_suggested_qty, suggestion_count, created_at FROM review_records ORDER BY created_at DESC LIMIT 2")
rows = cur.fetchall()
print('\n--- Latest reviews ---')
for r in rows:
    print(f"  {r['review_id']} | {r['status']} | qty={r['total_suggested_qty']} | count={r['suggestion_count']} | {r['created_at']}")

if rows:
    latest = rows[0]['review_id']
    cur.execute("SELECT sku, ai_suggested_qty, human_modified_qty, reason FROM review_items WHERE review_id=%s AND sku='TONER-ROSE-200ML'", (latest,))
    item = cur.fetchone()
    if item:
        print(f'\nTONER-ROSE-200ML in {latest}:')
        print(f'  ai_suggested: {item["ai_suggested_qty"]}')
        print(f'  human_modified: {item["human_modified_qty"]}')
        print(f'  reason: {item["reason"]}')
conn.close()

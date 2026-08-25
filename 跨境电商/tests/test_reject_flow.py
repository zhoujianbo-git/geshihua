import requests, json, time, pymysql

conn = pymysql.connect(host='127.0.0.1', user='root', password='123456', database='procurement_db', charset='utf8mb4')
cur = conn.cursor(pymysql.cursors.DictCursor)

# Find or create a pending review
cur.execute("SELECT review_id, status FROM review_records ORDER BY created_at DESC LIMIT 5")
rows = cur.fetchall()
print("=== Recent reviews ===")
pending_id = None
for r in rows:
    print(f"  {r['review_id']} | {r['status']}")
    if r['status'] == 'pending':
        pending_id = r['review_id']

if not pending_id:
    # Reset latest to pending
    latest = rows[0]['review_id']
    cur.execute(f"UPDATE review_records SET status='pending', reviewed_at=NULL WHERE review_id='{latest}'")
    conn.commit()
    pending_id = latest
    print(f"  Reset {latest} to pending")

print(f"\nUsing: {pending_id}")

# Test reject with TONER-ROSE-200ML = 300
print("\n=== Reject ===")
r = requests.post('http://localhost:9002/api/v1/n8n/webhook/review-callback', json={
    'review_id': pending_id,
    'status': 'rejected',
    'approver': 'TestUser',
    'modifications': {'TONER-ROSE-200ML': 300},
    'comment': 'test reject'
}, timeout=30)
print(f'status: {r.status_code}')
d = r.json()
data = d.get('data', {})

# Check modifications
mods = data.get('modifications', {})
toner = mods.get('TONER-ROSE-200ML', 'N/A')
print(f'TONER-ROSE-200ML qty: {toner}')

# Check retrigger result
rt = data.get('retrigger_result', {})
print(f'retrigger: {rt}')

# Check DB
print("\n=== DB check ===")
cur.execute("SELECT review_id, status, total_suggested_qty, suggestion_count, created_at FROM review_records ORDER BY created_at DESC LIMIT 3")
rows = cur.fetchall()
for r in rows:
    print(f"  {r['review_id']} | {r['status']} | qty={r['total_suggested_qty']} | cnt={r['suggestion_count']}")

# Check TONER-ROSE-200ML in latest review
newest = rows[0]['review_id']
cur.execute("SELECT sku, ai_suggested_qty, human_modified_qty, reason FROM review_items WHERE review_id=%s AND sku='TONER-ROSE-200ML'", (newest,))
item = cur.fetchone()
if item:
    print(f"\n=== {newest} TONER-ROSE-200ML ===")
    print(f"  ai_suggested: {item['ai_suggested_qty']}")
    print(f"  reason: {item['reason'][:80]}")

conn.close()
print("\n=== DONE ===")

"""推送 v5.0 工作流到 n8n"""
import requests, json

BASE = "http://localhost:5678"
s = requests.Session()

r = s.post(f"{BASE}/rest/login", json={"email": "admin@company.com", "password": "Admin123!"})
print(f"Login: {r.status_code}")

token = s.cookies.get("n8n-auth")
print(f"Token: {token[:30] if token else 'NONE'}...")

headers = {
    "browser-id": "test",
    "Content-Type": "application/json",
    "Cookie": f"n8n-auth={token}"
}

# List
r2 = requests.get(f"{BASE}/rest/workflows", headers=headers)
print(f"List: {r2.status_code}")
data = r2.json().get("data", [])
print(f"Found {len(data)} workflows")
for wf in data:
    print(f"  {wf['id']}: {wf['name']}")

wf_id = None
for wf in data:
    if "采购" in wf.get("name", ""):
        wf_id = wf["id"]

if not wf_id:
    # Create new
    with open(r"d:\跨境电商全域业务智能 Agent\n8n-workflows\采购补货工作流.json", "r", encoding="utf-8") as f:
        wf_data = json.load(f)
    wf_data.pop("tags", None)
    r3 = requests.post(f"{BASE}/rest/workflows", headers=headers, json=wf_data)
    print(f"Create: {r3.status_code}")
    if r3.status_code == 200:
        wf_id = r3.json().get("data", {}).get("id")
        print(f"Created workflow: {wf_id}")
        requests.post(f"{BASE}/rest/workflows/{wf_id}/activate", headers=headers)
        print("Activated")
else:
    with open(r"d:\跨境电商全域业务智能 Agent\n8n-workflows\采购补货工作流.json", "r", encoding="utf-8") as f:
        wf_data = json.load(f)
    wf_data.pop("tags", None)
    r3 = requests.patch(f"{BASE}/rest/workflows/{wf_id}", headers=headers, json=wf_data)
    print(f"Update: {r3.status_code}")
    if r3.status_code == 200:
        print("✅ Updated")
        requests.post(f"{BASE}/rest/workflows/{wf_id}/activate", headers=headers)
        print("Activated")
    else:
        print(r3.text[:500])

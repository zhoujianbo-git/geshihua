"""查看n8n发送的实际HTTP请求"""
import httpx
import json

BASE = "http://localhost:5678"
client = httpx.Client(base_url=BASE, timeout=15)

# Login
r = client.post("/rest/login", json={"email": "admin@company.com", "password": "Admin123!"})
token = client.cookies.get("n8n-auth", "")
headers = {"cookie": f"n8n-auth={token}"}

# Get execution
r = client.get("/rest/executions/5", headers=headers)
ex = r.json()["data"]
data = json.loads(ex["data"])

def resolve(ref):
    if isinstance(ref, str) and ref.isdigit():
        return data[int(ref)]
    return ref

# The error context has request: "37"
req_obj = resolve("37")
print("=== HTTP请求详情 (ref 37) ===")
if isinstance(req_obj, dict):
    for k, v in req_obj.items():
        val = resolve(v) if isinstance(v, str) else v
        print(f"  {k}: {str(val)[:500]}")

# Also check the node parameters (ref 38)
print("\n=== 节点参数 (ref 38) ===")
params_obj = resolve("38")
if isinstance(params_obj, dict):
    for k, v in params_obj.items():
        val = resolve(v) if isinstance(v, str) else v
        print(f"  {k}: {str(val)[:300]}")

# Check messages array (ref 42)
print("\n=== 错误消息 (ref 42) ===")
msg = resolve("42")
print(f"  {str(msg)[:500]}")

# Check node type (ref 40)
print("\n=== 节点类型 (ref 40) ===")
nt = resolve("40")
print(f"  {str(nt)[:200]}")

# Check position (ref 41)
print("\n=== 节点位置 (ref 41) ===")
pos = resolve("41")
if isinstance(pos, list):
    resolved_pos = [resolve(p) if isinstance(p, str) else p for p in pos]
    print(f"  {resolved_pos}")

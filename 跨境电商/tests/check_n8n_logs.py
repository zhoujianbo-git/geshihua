"""检查n8n工作流执行日志"""
import httpx
import json

BASE = "http://localhost:5678"
EMAIL = "admin@company.com"
PASSWORD = "Admin123!"

client = httpx.Client(base_url=BASE, timeout=15)

# Login
r = client.post("/rest/login", json={"email": EMAIL, "password": PASSWORD})
token = client.cookies.get("n8n-auth", "")
headers = {"cookie": f"n8n-auth={token}"}

# Get workflow executions
print("查看最近的工作流执行记录...")
r = client.get("/rest/executions?filter={}&take=5", headers=headers)
data = r.json().get("data", {})
results = data.get("results", [])
print(f"共 {len(results)} 条执行记录\n")

for ex in results:
    print(f"ID: {ex.get('id')}")
    print(f"  状态: {ex.get('status')}")
    print(f"  停止原因: {ex.get('stopReason', 'N/A')}")
    print(f"  时间: {ex.get('startedAt', 'N/A')}")
    
    # Check node execution details
    run_data = ex.get("data", {}).get("resultData", {}).get("runData", {})
    for node_name, node_runs in run_data.items():
        for nr in node_runs:
            if nr.get("error"):
                print(f"  ❌ 节点 [{node_name}] 错误:")
                err = nr["error"]
                if isinstance(err, dict):
                    print(f"     类型: {err.get('name', 'N/A')}")
                    print(f"     消息: {err.get('message', str(err)[:200])}")
                    # Check for more detail
                    desc = err.get("description", "")
                    if desc:
                        print(f"     详情: {desc[:300]}")
                else:
                    print(f"     {str(err)[:300]}")
            elif nr.get("executionStatus") == "error":
                print(f"  ❌ 节点 [{node_name}] 执行状态: error")
    print()

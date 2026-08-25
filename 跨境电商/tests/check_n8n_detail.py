"""获取n8n执行详细错误"""
import httpx
import json

BASE = "http://localhost:5678"
client = httpx.Client(base_url=BASE, timeout=15)

# Login
r = client.post("/rest/login", json={"email": "admin@company.com", "password": "Admin123!"})
token = client.cookies.get("n8n-auth", "")
headers = {"cookie": f"n8n-auth={token}"}

# Get latest execution with full data
print("获取最近一次执行的详细信息...")
r = client.get("/rest/executions/3", headers=headers)
ex = r.json().get("data", {})

# Print full structure keys
print(f"Keys: {list(ex.keys())}")
print(f"Status: {ex.get('status')}")

# Get run data
run_data = ex.get("data", {})
if isinstance(run_data, str):
    try:
        run_data = json.loads(run_data)
    except:
        pass
if run_data and isinstance(run_data, dict):
    print(f"Data keys: {list(run_data.keys())}")
    result = run_data.get("resultData", {})
    print(f"ResultData keys: {list(result.keys())}")
    
    # Error at workflow level
    if result.get("error"):
        print(f"\n工作流级别错误:")
        print(json.dumps(result["error"], indent=2, ensure_ascii=False)[:1000])
    
    # Node-level errors
    rd = result.get("runData", {})
    for node_name, runs in rd.items():
        for run in runs:
            status = run.get("executionStatus", "unknown")
            print(f"\n节点: {node_name} (status={status})")
            if run.get("error"):
                print(f"  ERROR: {json.dumps(run['error'], indent=2, ensure_ascii=False)[:500]}")
            if run.get("data", {}).get("main"):
                main = run["data"]["main"]
                if main and main[0]:
                    for item in main[0][:2]:
                        j = item.get("json", {})
                        if "error" in str(j).lower():
                            print(f"  Data: {json.dumps(j, ensure_ascii=False)[:300]}")
else:
    # Maybe the data is directly in the response
    print(f"Full response (first 2000 chars):")
    print(json.dumps(ex, indent=2, ensure_ascii=False)[:2000])

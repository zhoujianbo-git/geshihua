"""获取最新n8n执行详细错误"""
import httpx
import json

BASE = "http://localhost:5678"
client = httpx.Client(base_url=BASE, timeout=15)

# Login
r = client.post("/rest/login", json={"email": "admin@company.com", "password": "Admin123!"})
token = client.cookies.get("n8n-auth", "")
headers = {"cookie": f"n8n-auth={token}"}

# Get latest executions
r = client.get("/rest/executions?filter={}&take=1", headers=headers)
results = r.json().get("data", {}).get("results", [])
if not results:
    print("没有执行记录")
    exit()

ex_id = results[0]["id"]
print(f"执行ID: {ex_id}, 状态: {results[0]['status']}")

# Get full execution data
r = client.get(f"/rest/executions/{ex_id}", headers=headers)
ex = r.json().get("data", {})

# Parse data
raw = ex.get("data", "")
if isinstance(raw, str):
    # n8n v1.80 uses flatted format - array of refs
    try:
        data = json.loads(raw)
        print(f"\nFlatted data type: {type(data)}")
        if isinstance(data, list):
            print(f"Flatted array length: {len(data)}")
            # Print first few elements to understand structure
            for i, item in enumerate(data[:5]):
                if isinstance(item, str):
                    print(f"  [{i}]: str = {item[:100]}")
                elif isinstance(item, dict):
                    print(f"  [{i}]: dict keys = {list(item.keys())[:10]}")
                elif item is None:
                    print(f"  [{i}]: null")
                else:
                    print(f"  [{i}]: {type(item).__name__} = {str(item)[:100]}")
    except:
        print(f"Cannot parse data: {str(raw)[:500]}")
elif isinstance(raw, dict):
    print(f"Data keys: {list(raw.keys())}")
    result = raw.get("resultData", {})
    error = result.get("error")
    if error:
        print(f"\n错误: {json.dumps(error, indent=2, ensure_ascii=False)[:800]}")
    
    run_data = result.get("runData", {})
    for node_name, runs in run_data.items():
        for run in runs:
            status = run.get("executionStatus", "?")
            err = run.get("error")
            print(f"\n节点: {node_name} ({status})")
            if err:
                if isinstance(err, dict):
                    print(f"  message: {err.get('message', '')[:200]}")
                    print(f"  description: {err.get('description', '')[:200]}")
                    print(f"  httpCode: {err.get('httpCode', 'N/A')}")
                else:
                    print(f"  {str(err)[:300]}")
            # Check output data
            output = run.get("data", {})
            if output and isinstance(output, dict):
                main = output.get("main", [])
                if main and main[0]:
                    sample = main[0][0] if main[0] else {}
                    j = sample.get("json", {})
                    print(f"  输出: {json.dumps(j, ensure_ascii=False)[:200]}")

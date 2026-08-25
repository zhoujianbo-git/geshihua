"""解析n8n flatted格式的执行数据"""
import httpx
import json

BASE = "http://localhost:5678"
client = httpx.Client(base_url=BASE, timeout=15)

# Login
r = client.post("/rest/login", json={"email": "admin@company.com", "password": "Admin123!"})
token = client.cookies.get("n8n-auth", "")
headers = {"cookie": f"n8n-auth={token}"}

# Get latest execution
r = client.get("/rest/executions?filter={}&take=1", headers=headers)
ex_id = r.json()["data"]["results"][0]["id"]
print(f"执行ID: {ex_id}")

r = client.get(f"/rest/executions/{ex_id}", headers=headers)
ex = r.json()["data"]
raw = ex.get("data", "")

if isinstance(raw, str):
    data = json.loads(raw)
    
    # n8n flatted format: data[0] = {startData: "1", resultData: "2", executionData: "3"}
    # Strings like "1" are references to indices in the array
    def resolve(ref, arr):
        if isinstance(ref, str) and ref.isdigit():
            return arr[int(ref)]
        return ref
    
    # Get error info
    root = data[0]
    result_data = resolve(root.get("resultData"), data)
    error_ref = result_data.get("error")
    error_obj = resolve(error_ref, data) if error_ref else None
    
    if error_obj:
        print(f"\n=== 工作流级别错误 ===")
        for k, v in error_obj.items():
            val = resolve(v, data) if isinstance(v, str) and v.isdigit() else v
            if isinstance(val, str):
                print(f"  {k}: {val[:300]}")
            elif isinstance(val, dict):
                print(f"  {k}: {json.dumps(val, ensure_ascii=False)[:300]}")
            elif isinstance(val, list):
                # resolve array refs
                resolved = []
                for item in val:
                    if isinstance(item, str) and item.isdigit():
                        resolved.append(resolve(item, data))
                    else:
                        resolved.append(item)
                print(f"  {k}: {json.dumps(resolved, ensure_ascii=False)[:500]}")
            else:
                print(f"  {k}: {val}")
    
    # Get run data for node-level details
    run_data_ref = result_data.get("runData")
    run_data = resolve(run_data_ref, data) if run_data_ref else {}
    
    print(f"\n=== 节点执行详情 ===")
    for node_name, runs_ref in run_data.items():
        runs = resolve(runs_ref, data) if isinstance(runs_ref, str) and runs_ref.isdigit() else runs_ref
        if isinstance(runs, list):
            for run_ref in runs:
                run = resolve(run_ref, data) if isinstance(run_ref, str) and run_ref.isdigit() else run_ref
                if isinstance(run, dict):
                    status = run.get("executionStatus", "?")
                    err = run.get("error")
                    print(f"\n  [{node_name}] status={status}")
                    if err:
                        err_obj = resolve(err, data) if isinstance(err, str) and err.isdigit() else err
                        if isinstance(err_obj, dict):
                            msg = err_obj.get("message", "")
                            msg = resolve(msg, data) if isinstance(msg, str) and msg.isdigit() else msg
                            desc = err_obj.get("description", "")
                            desc = resolve(desc, data) if isinstance(desc, str) and desc.isdigit() else desc
                            http_code = err_obj.get("httpCode", "")
                            http_code = resolve(http_code, data) if isinstance(http_code, str) and http_code.isdigit() else http_code
                            print(f"    httpCode: {http_code}")
                            print(f"    message: {str(msg)[:200]}")
                            print(f"    description: {str(desc)[:200]}")
                            stack = err_obj.get("stack", "")
                            stack = resolve(stack, data) if isinstance(stack, str) and stack.isdigit() else stack
                            if stack:
                                print(f"    stack: {str(stack)[:300]}")
                        else:
                            print(f"    error: {str(err_obj)[:300]}")

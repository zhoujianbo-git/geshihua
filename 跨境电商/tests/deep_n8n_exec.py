"""深入查看创建人工审核节点的执行数据"""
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

print(f"Flatted array length: {len(data)}")

# Resolve function
def resolve(ref):
    if isinstance(ref, str) and ref.isdigit():
        return data[int(ref)]
    return ref

# Get run data for 创建人工审核
node_map = data[4]  # {"创建人工审核": "17", ...}
review_ref = node_map.get("创建人工审核", "")
print(f"\n创建人工审核 ref: {review_ref}")

if review_ref and review_ref.isdigit():
    run_array_ref = resolve(review_ref)  # This should be an array of run refs
    print(f"Run array type: {type(run_array_ref)}")
    if isinstance(run_array_ref, list):
        for run_ref in run_array_ref:
            run = resolve(run_ref) if isinstance(run_ref, str) else run_ref
            if isinstance(run, dict):
                print(f"\nRun status: {run.get('executionStatus')}")
                
                # Check error details
                err = run.get("error")
                if err:
                    err_obj = resolve(err)
                    if isinstance(err_obj, dict):
                        for k, v in err_obj.items():
                            val = resolve(v) if isinstance(v, str) else v
                            if k == "stack":
                                continue
                            print(f"  error.{k}: {str(val)[:300]}")
                
                # Check input data - what was sent to the API
                input_data = run.get("inputOverride")
                if input_data:
                    inp = resolve(input_data) if isinstance(input_data, str) else input_data
                    print(f"\n  Input override: {json.dumps(inp, ensure_ascii=False)[:500]}")
                
                # Check data field
                run_data = run.get("data")
                if run_data:
                    rd = resolve(run_data) if isinstance(run_data, str) else run_data
                    if isinstance(rd, dict):
                        main = rd.get("main", [])
                        if main:
                            for i, m in enumerate(main):
                                m_resolved = resolve(m) if isinstance(m, str) else m
                                if isinstance(m_resolved, list):
                                    for j, item in enumerate(m_resolved):
                                        item_resolved = resolve(item) if isinstance(item, str) else item
                                        if isinstance(item_resolved, dict):
                                            j_data = item_resolved.get("json", {})
                                            j_resolved = resolve(j_data) if isinstance(j_data, str) else j_data
                                            print(f"\n  Output main[{i}][{j}].json: {json.dumps(j_resolved, ensure_ascii=False)[:300]}")

# Also check what the AI分析 node outputted (since that's the input to create-review)
ai_ref = node_map.get("AI智能分析-计算建议采购量", "")
print(f"\n\nAI智能分析 ref: {ai_ref}")
if ai_ref and ai_ref.isdigit():
    ai_runs = resolve(ai_ref)
    if isinstance(ai_runs, list):
        for run_ref in ai_runs:
            run = resolve(run_ref)
            if isinstance(run, dict):
                rd = run.get("data")
                if rd:
                    rd_obj = resolve(rd) if isinstance(rd, str) else rd
                    if isinstance(rd_obj, dict):
                        main = rd_obj.get("main", [])
                        if main:
                            for i, m in enumerate(main):
                                m_resolved = resolve(m) if isinstance(m, str) else m
                                if isinstance(m_resolved, list) and len(m_resolved) > 0:
                                    item = resolve(m_resolved[0]) if isinstance(m_resolved[0], str) else m_resolved[0]
                                    if isinstance(item, dict):
                                        j_data = item.get("json", {})
                                        j_resolved = resolve(j_data) if isinstance(j_data, str) else j_data
                                        if isinstance(j_resolved, dict):
                                            print(f"  AI输出keys: {list(j_resolved.keys())}")
                                            data_field = j_resolved.get("data", {})
                                            if isinstance(data_field, dict):
                                                print(f"  data keys: {list(data_field.keys())}")
                                                suggs = data_field.get("suggestions", [])
                                                print(f"  suggestions count: {len(suggs)}")
                                                if suggs:
                                                    print(f"  first suggestion keys: {list(suggs[0].keys()) if isinstance(suggs[0], dict) else type(suggs[0])}")

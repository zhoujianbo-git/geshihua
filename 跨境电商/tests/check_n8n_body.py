"""查看n8n发送的请求body的实际值"""
import httpx
import json

BASE = "http://localhost:5678"
client = httpx.Client(base_url=BASE, timeout=15)
r = client.post("/rest/login", json={"email": "admin@company.com", "password": "Admin123!"})
token = client.cookies.get("n8n-auth", "")
headers = {"cookie": f"n8n-auth={token}"}

r = client.get("/rest/executions/5", headers=headers)
ex = r.json()["data"]
data = json.loads(ex["data"])

def resolve(ref):
    if isinstance(ref, str) and ref.isdigit():
        return data[int(ref)]
    return ref

def deep_resolve(obj, depth=0):
    if depth > 10:
        return obj
    if isinstance(obj, str) and obj.isdigit():
        return deep_resolve(resolve(obj), depth+1)
    if isinstance(obj, dict):
        return {k: deep_resolve(v, depth+1) for k, v in obj.items()}
    if isinstance(obj, list):
        return [deep_resolve(item, depth+1) for item in obj]
    return obj

# Resolve the request body
req_obj = resolve("37")
body = req_obj.get("body", {})
print("=== 请求Body (resolved) ===")
resolved_body = deep_resolve(body)
# Print suggestions count and first item
if "suggestions" in resolved_body:
    suggs = resolved_body["suggestions"]
    print(f"  suggestions type: {type(suggs).__name__}")
    if isinstance(suggs, list):
        print(f"  suggestions count: {len(suggs)}")
        if suggs:
            print(f"  first suggestion: {json.dumps(suggs[0], ensure_ascii=False)[:300]}")
    else:
        print(f"  suggestions value: {str(suggs)[:300]}")

for k, v in resolved_body.items():
    if k != "suggestions":
        print(f"  {k}: {v}")

# Also check the AI analysis output to see what data.suggestions looks like
print("\n=== AI分析节点的输出 ===")
node_map = data[4]
ai_ref = node_map.get("AI智能分析-计算建议采购量", "")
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
                        if main and isinstance(main, list):
                            for i, m in enumerate(main):
                                m_val = resolve(m) if isinstance(m, str) else m
                                if isinstance(m_val, list) and m_val:
                                    first_item = resolve(m_val[0]) if isinstance(m_val[0], str) else m_val[0]
                                    if isinstance(first_item, dict):
                                        j = first_item.get("json", {})
                                        j_val = deep_resolve(j)
                                        print(f"  json keys: {list(j_val.keys())}")
                                        if "data" in j_val and isinstance(j_val["data"], dict):
                                            print(f"  data.suggestions count: {len(j_val['data'].get('suggestions', []))}")
                                            suggs = j_val["data"].get("suggestions", [])
                                            if suggs:
                                                print(f"  first: {json.dumps(suggs[0], ensure_ascii=False)[:200]}")

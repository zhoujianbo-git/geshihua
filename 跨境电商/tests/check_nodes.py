"""查看n8n工作流节点详细配置"""
import httpx, json

s = httpx.Client(base_url="http://localhost:5678", timeout=10)
r = s.post("/rest/login", json={"email": "admin@company.com", "password": "Admin123!"})
cookies = dict(r.cookies)

r2 = s.get("/rest/workflows/rNSEIivr3aC15tmB", cookies=cookies)
wf = r2.json().get("data", {})

for node in wf.get("nodes", []):
    name = node.get("name", "?")
    ntype = node.get("type", "?")
    params = node.get("parameters", {})
    print(f"\n{'='*60}")
    print(f"节点: {name}")
    print(f"类型: {ntype}")
    # 只打印关键参数
    if "path" in params:
        print(f"  path: {params['path']}")
    if "httpMethod" in params:
        print(f"  httpMethod: {params['httpMethod']}")
    if "url" in params:
        print(f"  url: {params['url']}")
    if "method" in params:
        print(f"  method: {params['method']}")
    if "responseMode" in params:
        print(f"  responseMode: {params['responseMode']}")
    if "conditions" in params:
        print(f"  conditions: {json.dumps(params['conditions'], ensure_ascii=False)[:200]}")
    if "assignments" in params:
        print(f"  assignments: {json.dumps(params['assignments'], ensure_ascii=False)[:200]}")

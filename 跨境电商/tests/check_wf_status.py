"""检查n8n工作流状态并重新导入"""
import httpx, json

s = httpx.Client(base_url="http://localhost:5678", timeout=10)

# 登录
r = s.post("/rest/login", json={"email": "admin@company.com", "password": "Admin123!"})
print(f"Login: {r.status_code}")
cookies = dict(r.cookies)

# 查看工作流
r2 = s.get("/rest/workflows", cookies=cookies)
wfs = r2.json().get("data", [])
print(f"\n工作流数量: {len(wfs)}")
for w in wfs:
    wid = w.get('id')
    name = w.get('name')
    active = w.get('active')
    # 查看工作流详情
    r3 = s.get(f"/rest/workflows/{wid}", cookies=cookies)
    detail = r3.json().get("data", {})
    nodes = detail.get("nodes", [])
    print(f"  id={wid} name={name} active={active} nodes={len(nodes)}")
    if not nodes:
        print(f"    ⚠️ 工作流节点为空！")
    else:
        for n in nodes:
            print(f"    - {n.get('name', '?')} ({n.get('type', '?')})")

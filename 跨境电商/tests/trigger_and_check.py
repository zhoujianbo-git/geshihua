"""手动触发工作流并检查执行状态"""
import httpx, time, json

s = httpx.Client(base_url="http://localhost:5678", timeout=30)

# 登录
r = s.post("/rest/login", json={"email": "admin@company.com", "password": "Admin123!"})
print(f"Login: {r.status_code}")
cookies = dict(r.cookies)

# 检查工作流状态
r0 = s.get("/rest/workflows/rNSEIivr3aC15tmB", cookies=cookies)
wf = r0.json().get("data", {})
print(f"工作流: {wf.get('name')}, active: {wf.get('active')}")

# 触发工作流 - 根据 active 状态选择路径
prefix = "webhook" if wf.get("active") else "webhook-test"
trigger_url = f"/{prefix}/procurement/manual-trigger"
print(f"\n触发工作流: POST http://localhost:5678{trigger_url}")
r2 = s.post(trigger_url, json={"trigger_type": "manual"})
print(f"Trigger status: {r2.status_code}")
print(f"Trigger response: {r2.text[:500]}")

if r2.status_code == 200:
    print("\n等待15秒让工作流执行...")
    time.sleep(15)

    # 查看最近的执行
    r3 = s.get("/rest/workflows/rNSEIivr3aC15tmB/executions?limit=3", cookies=cookies)
    execs = r3.json().get("data", {}).get("results", [])
    print(f"\n最近 {len(execs)} 次执行:")
    for ex in execs:
        eid = ex.get("id")
        status = ex.get("status")
        finished = ex.get("finished")
        started = ex.get("startedAt")
        stopped = ex.get("stoppedAt", "")
        print(f"\n执行ID: {eid}")
        print(f"  状态: {status}, 完成: {finished}")
        print(f"  开始: {started}")
        if stopped:
            print(f"  结束: {stopped}")
        # 查看执行详情
        r4 = s.get(f"/rest/executions/{eid}", cookies=cookies)
        detail = r4.json().get("data", {})
        nodes_data = detail.get("data", {}).get("resultData", {}).get("runData", {})
        for node_name, node_runs in nodes_data.items():
            if node_runs:
                last_run = node_runs[-1] if isinstance(node_runs, list) else node_runs
                exec_status = last_run.get("executionStatus", "?")
                error = last_run.get("error", None)
                print(f"  节点 {node_name}: {exec_status}")
                if error:
                    err_str = json.dumps(error, ensure_ascii=False)[:300]
                    print(f"    错误: {err_str}")

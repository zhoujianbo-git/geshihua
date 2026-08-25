"""控制台接口测试：overview/agents/settings + 4 保底空壳"""
from fastapi import FastAPI
from fastapi.testclient import TestClient

import gateway.console_api as capi


def _app() -> FastAPI:
    app = FastAPI()
    app.include_router(capi.router)
    return app


def test_overview_structure():
    client = TestClient(_app())
    r = client.get("/api/dashboard/overview")
    assert r.status_code == 200
    data = r.json()
    assert "generated_at" in data
    assert data["service"]["status"] == "ok"
    assert "port" in data["service"]
    assert "active_sessions" in data["service"]
    assert "configured" in data["feishu"]
    assert "thread_running" in data["feishu"]
    assert "last_error" in data["feishu"]
    for k in ("today_orders", "today_sales", "ad_spend", "roas",
              "reconcile_diffs", "high_severity_diffs", "last_sync_at"):
        assert k in data["metrics"]
    assert isinstance(data["pending_interventions"], list)


def test_agents_six():
    client = TestClient(_app())
    r = client.get("/api/dashboard/agents")
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) == 6
    ids = {a["id"] for a in items}
    assert ids == {"router", "service", "order_query", "aftersale", "risk_control", "sync"}
    for a in items:
        assert a["name"] and a["description"] and a["kind"]


def test_settings_fields():
    client = TestClient(_app())
    r = client.get("/api/console/settings")
    assert r.status_code == 200
    data = r.json()
    assert "environment" in data
    assert data["service"]["port"]
    assert "configured" in data["feishu"]
    assert "configured" in data["llm"]
    assert "origin" in data["n8n"]
    assert "knowledge_directory" in data["storage"]
    assert "database_exists" in data["storage"]


def test_empty_shell_endpoints():
    client = TestClient(_app())
    cases = [
        ("/api/console/sync", ["orders", "payments", "ad_spends", "differences"]),
        ("/api/console/reconcile", ["total", "high", "medium", "low"]),
        ("/api/console/aftersale", ["total", "pending", "approved", "rejected"]),
        ("/api/console/risk", ["total", "high", "medium"]),
    ]
    for path, keys in cases:
        r = client.get(path)
        assert r.status_code == 200, f"{path} {r.status_code}: {r.text}"
        data = r.json()
        assert "generated_at" in data
        for k in keys:
            assert data["summary"][k] == 0, f"{path} summary.{k}={data['summary'][k]}"
        assert data["items"] == []


def test_console_endpoints_no_auth_required():
    """控制台接口在 auth 中间件下免鉴权（白名单放行，前端免密访问）"""
    from gateway.middleware.auth_middle import setup_auth

    app = FastAPI()
    app.include_router(capi.router)
    setup_auth(app)
    client = TestClient(app)
    for path in ("/api/dashboard/overview", "/api/dashboard/agents", "/api/console/settings"):
        r = client.get(path)  # 不带 X-API-Key
        assert r.status_code == 200, f"{path} {r.status_code}: {r.text}"


def test_chat_and_session_routes_no_auth_required():
    """智能对话与会话清理接口在 auth 中间件下免鉴权（前端免密访问）"""
    from gateway.middleware.auth_middle import setup_auth

    app = FastAPI()

    @app.post("/api/chat")
    async def chat_stub():
        return {"ok": True}

    @app.delete("/api/sessions/{session_id}")
    async def delete_stub(session_id: str):
        return {"ok": True}

    @app.post("/api/reset/{session_id}")
    async def reset_stub(session_id: str):
        return {"ok": True}

    setup_auth(app)
    client = TestClient(app)

    assert client.post("/api/chat", json={"message": "hi"}).status_code == 200
    assert client.delete("/api/sessions/abc").status_code == 200
    assert client.post("/api/reset/abc").status_code == 200

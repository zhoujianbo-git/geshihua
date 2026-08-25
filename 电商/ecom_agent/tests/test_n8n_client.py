"""N8n 客户端测试：WebhookClient + CallbackHandler

使用 httpx.MockTransport 注入，避免真实网络调用。
"""
import json

import httpx
import pytest

from core.exceptions import N8nError
from core.human_in_loop import HumanInLoop, APPROVED, REJECTED
from tools.n8n_client.webhook_client import WebhookClient
from tools.n8n_client.callback_handler import CallbackHandler, default_handler


def _parse_body(request: httpx.Request) -> dict:
    """解析 request 的 JSON body"""
    return json.loads(request.content)


# ========== WebhookClient 测试 ==========

def _make_client(handler, base_url="http://n8n.test"):
    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(transport=transport)
    return WebhookClient(base_url=base_url, client=client)


async def test_trigger_workflow_success():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["json"] = _parse_body(request)
        return httpx.Response(200, json={"ok": True, "workflow_id": "wf-1"})

    client = _make_client(handler)
    try:
        result = await client.trigger_workflow(
            "after-sale-ticket",
            {"order_id": "ORD20240001"},
            thread_id="sess_xxx",
        )
    finally:
        await client.close()

    assert result == {"ok": True, "workflow_id": "wf-1"}
    assert captured["url"] == "http://n8n.test/webhook/after-sale-ticket"
    # 注入字段存在
    assert captured["json"]["order_id"] == "ORD20240001"
    assert captured["json"]["thread_id"] == "sess_xxx"
    assert captured["json"]["callback_url"]
    assert captured["json"]["request_id"].startswith("req_")


async def test_trigger_workflow_workflow_id_strips_leading_slash():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        return httpx.Response(200, json={"ok": True})

    client = _make_client(handler)
    try:
        await client.trigger_workflow("/my-wf", {})
    finally:
        await client.close()
    assert captured["url"] == "http://n8n.test/webhook/my-wf"


async def test_trigger_workflow_empty_id_raises():
    client = _make_client(lambda r: httpx.Response(200, json={}))
    try:
        with pytest.raises(N8nError):
            await client.trigger_workflow("", {})
    finally:
        await client.close()


async def test_trigger_workflow_4xx_raises_no_retry():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, text="not found")

    client = _make_client(handler)
    try:
        with pytest.raises(N8nError) as exc:
            await client.trigger_workflow("missing", {})
        assert "HTTP 404" in str(exc.value)
        assert exc.value.workflow_id == "missing"
    finally:
        await client.close()


async def test_trigger_workflow_5xx_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="server error")

    client = _make_client(handler)
    try:
        with pytest.raises(N8nError) as exc:
            await client.trigger_workflow("bad", {})
        assert "HTTP 500" in str(exc.value)
    finally:
        await client.close()


async def test_trigger_workflow_network_error_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    client = _make_client(handler)
    try:
        with pytest.raises(N8nError) as exc:
            await client.trigger_workflow("any", {})
        assert "网络错误" in str(exc.value)
    finally:
        await client.close()


async def test_trigger_workflow_invalid_json_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="not json")

    client = _make_client(handler)
    try:
        with pytest.raises(N8nError) as exc:
            await client.trigger_workflow("wf", {})
        assert "解析失败" in str(exc.value)
    finally:
        await client.close()


async def test_trigger_workflow_payload_preserves_business_callback_url():
    """业务传入的 callback_url 不应被覆盖"""
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["json"] = _parse_body(request)
        return httpx.Response(200, json={})

    client = _make_client(handler)
    try:
        await client.trigger_workflow(
            "wf",
            {"callback_url": "http://biz.example/cb"},
        )
    finally:
        await client.close()
    assert captured["json"]["callback_url"] == "http://biz.example/cb"


async def test_trigger_workflow_fire_and_forget_on_slow_response():
    """n8n 慢响应（工作流跑完才返回）→ fire-and-forget 返回 accepted，不阻塞

    回归 2026-08-10：trigger_workflow 曾阻塞等 n8n 工作流完成（~17s），
    导致对话安抚语与对账卡片同时、甚至晚于卡片到达用户。
    """
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("n8n workflow still running")

    client = _make_client(handler)
    try:
        result = await client.trigger_workflow(
            "sync-collect", {"target_day": "2026-08-07"}, thread_id="sess_fire",
        )
    finally:
        await client.close()
    assert result["status"] == "accepted"
    assert result["workflow_id"] == "sync-collect"
    assert result["thread_id"] == "sess_fire"


def test_webhook_client_uses_settings_default():
    """不传 base_url 时使用 settings.N8N_HOST"""
    client = WebhookClient()
    # settings.N8N_HOST 默认 http://127.0.0.1:5678
    assert client.base_url == "http://127.0.0.1:5678"
    assert client.callback_url == "http://127.0.0.1:8000/api/n8n/callback"


# ========== CallbackHandler 测试 ==========

def test_callback_handle_approved_resumes_intervention():
    hil = HumanInLoop()
    handler = CallbackHandler(hil=hil)

    req = hil.pause("thread-1", "大额退款审核")
    result = handler.handle({
        "request_id": "req-1",
        "intervention_id": req.id,
        "approved": True,
        "comment": "已核实",
    })
    assert result["ok"] is True
    assert result["duplicated"] is False
    assert result["intervention_id"] == req.id
    assert result["thread_id"] == "thread-1"
    assert result["status"] == APPROVED

    updated = hil.get(req.id)
    assert updated.status == APPROVED
    assert updated.review_comment == "已核实"


def test_callback_handle_rejected_resumes_intervention():
    hil = HumanInLoop()
    handler = CallbackHandler(hil=hil)

    req = hil.pause("thread-2", "审核")
    result = handler.handle({
        "request_id": "req-2",
        "intervention_id": req.id,
        "approved": False,
    })
    assert result["status"] == REJECTED
    updated = hil.get(req.id)
    assert updated.review_comment == "N8n 自动审批拒绝"


def test_callback_handle_idempotent_on_duplicate_request_id():
    hil = HumanInLoop()
    handler = CallbackHandler(hil=hil)

    req = hil.pause("thread-3", "审核")
    payload = {
        "request_id": "req-dup",
        "intervention_id": req.id,
        "approved": True,
    }
    first = handler.handle(payload)
    second = handler.handle(payload)
    assert first["duplicated"] is False
    assert second["duplicated"] is True
    assert second["ok"] is True


def test_callback_handle_missing_intervention_id_raises():
    handler = CallbackHandler(hil=HumanInLoop())
    with pytest.raises(N8nError):
        handler.handle({"request_id": "req-x"})


def test_callback_handle_non_dict_payload_raises():
    handler = CallbackHandler(hil=HumanInLoop())
    with pytest.raises(N8nError):
        handler.handle("not a dict")  # type: ignore[arg-type]


def test_callback_handle_unknown_intervention_raises():
    hil = HumanInLoop()
    handler = CallbackHandler(hil=hil)
    with pytest.raises(N8nError) as exc:
        handler.handle({
            "request_id": "req-y",
            "intervention_id": "hi_nonexistent",
            "approved": True,
        })
    assert "回调唤醒失败" in str(exc.value)


def test_callback_handle_auto_comment_when_missing():
    hil = HumanInLoop()
    handler = CallbackHandler(hil=hil)
    req = hil.pause("thread-4", "审核")
    handler.handle({
        "intervention_id": req.id,
        "approved": True,
    })
    assert hil.get(req.id).review_comment == "N8n 自动审批通过"


def test_callback_list_processed_sorted_by_time():
    import time
    hil = HumanInLoop()
    handler = CallbackHandler(hil=hil)
    req1 = hil.pause("t1", "r1")
    handler.handle({"request_id": "r-1", "intervention_id": req1.id, "approved": True})
    time.sleep(0.01)
    req2 = hil.pause("t2", "r2")
    handler.handle({"request_id": "r-2", "intervention_id": req2.id, "approved": True})
    assert handler.list_processed() == ["r-1", "r-2"]


def test_default_handler_is_callback_handler():
    from tools.n8n_client.callback_handler import default_handler as dh
    assert isinstance(dh, CallbackHandler)

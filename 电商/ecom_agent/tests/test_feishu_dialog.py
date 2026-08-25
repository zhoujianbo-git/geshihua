"""飞书机器人对话承接测试

覆盖：事件解析、mention 剥离、事件过滤、会话复用、
     Agent 调用（mock chat）、飞书消息发送（mock httpx）。
全部 mock，无真实网络调用。
"""
import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from feishu_sdk import dialog
from gateway.api_router import ChatResponse


# ── 测试辅助：构造 im.message.receive_v1 事件对象 ──

def _mk_event(**kwargs):
    """构造简化版事件对象（SimpleNamespace，不依赖 lark 模型）"""
    sender_id = SimpleNamespace(open_id=kwargs.get("open_id", "ou_123"))
    sender = SimpleNamespace(
        sender_type=kwargs.get("sender_type", "user"), sender_id=sender_id
    )
    message = SimpleNamespace(
        chat_id=kwargs.get("chat_id", "oc_123"),
        chat_type=kwargs.get("chat_type", "p2p"),
        message_type=kwargs.get("message_type", "text"),
        content=kwargs.get("content", json.dumps({"text": "你好"})),
        mentions=kwargs.get("mentions", []),
    )
    header = SimpleNamespace(event_type=kwargs.get("event_type", "im.message.receive_v1"))
    data = SimpleNamespace(
        header=header, event=SimpleNamespace(sender=sender, message=message)
    )
    return data


def _mk_mention(key: str = "_user_1"):
    return SimpleNamespace(key=key)


# ── 文本解析与 mention 剥离 ──

def test_parse_text_content_json():
    raw = json.dumps({"text": "  查一下订单  "})
    assert dialog._parse_text_content(raw) == "查一下订单"


def test_parse_text_content_invalid_json():
    assert dialog._parse_text_content("not-json") == "not-json"


def test_parse_text_content_empty():
    assert dialog._parse_text_content("") == ""
    assert dialog._parse_text_content(None) == ""


def test_strip_mentions():
    text = "@_user_1  @_user_2 帮我查订单"
    mentions = [_mk_mention("_user_1"), _mk_mention("_user_2")]
    assert dialog._strip_mentions(text, mentions) == "帮我查订单"


def test_strip_mentions_none():
    assert dialog._strip_mentions("你好", None) == "你好"


# ── 事件解析与过滤 ──

def test_extract_event():
    ev = dialog._extract_event(_mk_event())
    assert ev is not None
    assert ev["open_id"] == "ou_123"
    assert ev["chat_type"] == "p2p"
    assert ev["message_type"] == "text"
    assert ev["sender_type"] == "user"
    assert ev["event_type"] == "im.message.receive_v1"


def test_extract_event_missing_event():
    assert dialog._extract_event(SimpleNamespace(header=SimpleNamespace())) is None


@pytest.mark.parametrize(
    "kwargs,expected",
    [
        # 正常单聊文本 → 处理
        ({"sender_type": "user", "chat_type": "p2p", "message_type": "text"}, True),
        # 机器人自身消息 → 跳过
        ({"sender_type": "app"}, False),
        # 非文本 → 跳过
        ({"message_type": "image"}, False),
        # 群聊未 @ → 跳过
        ({"chat_type": "group", "mentions": []}, False),
        # 群聊已 @ → 处理
        ({"chat_type": "group", "mentions": [_mk_mention()]}, True),
    ],
)
def test_should_handle(kwargs, expected):
    ev = dialog._extract_event(_mk_event(**kwargs))
    assert ev is not None
    assert dialog._should_handle(ev) is expected


# ── 入口回调：投递主 loop ──

def test_handle_message_event_submits(monkeypatch):
    submitted = []
    monkeypatch.setattr(dialog, "_submit", lambda coro: submitted.append(coro) or coro.close())
    dialog.handle_message_event(_mk_event())
    assert len(submitted) == 1


def test_handle_message_event_filters(monkeypatch):
    submitted = []
    monkeypatch.setattr(dialog, "_submit", lambda coro: submitted.append(coro) or coro.close())
    # 机器人自身消息 → 不投递
    dialog.handle_message_event(_mk_event(sender_type="app"))
    # 非 im.message 事件 → 不投递
    dialog.handle_message_event(_mk_event(event_type="approval.instance.status.changed.v4"))
    assert submitted == []


def test_submit_without_main_loop(monkeypatch, caplog):
    monkeypatch.setattr(dialog, "_main_loop", None)
    coro = dialog._process_message({})
    dialog._submit(coro)
    coro.close()
    assert "未设置" in caplog.text


# ── 对话处理：跑 Agent 并回复 ──

async def test_process_message_p2p(monkeypatch):
    """单聊：回复发给 open_id"""
    sent = {}

    async def fake_chat(req):
        return ChatResponse(session_id=req.session_id, reply="订单号 123456，已发货", routed_agent="order_query")

    async def fake_send(receive_id, text, receive_id_type="open_id"):
        sent["receive_id"] = receive_id
        sent["receive_id_type"] = receive_id_type
        sent["text"] = text

    monkeypatch.setattr(dialog, "_send_text", fake_send)
    with patch("gateway.api_router.chat", side_effect=fake_chat):
        await dialog._process_message(dialog._extract_event(_mk_event()))

    assert sent["receive_id"] == "ou_123"
    assert sent["receive_id_type"] == "open_id"
    assert "订单号" in sent["text"]


async def test_process_message_group(monkeypatch):
    """群聊 @：回复发到 chat_id"""
    sent = {}

    async def fake_chat(req):
        return ChatResponse(session_id=req.session_id, reply="在的，有什么可以帮您", routed_agent="service")

    async def fake_send(receive_id, text, receive_id_type="open_id"):
        sent["receive_id"] = receive_id
        sent["receive_id_type"] = receive_id_type

    monkeypatch.setattr(dialog, "_send_text", fake_send)
    ev = dialog._extract_event(
        _mk_event(chat_type="group", chat_id="oc_group_1", mentions=[_mk_mention()],
                  content=json.dumps({"text": "@_user_1 在吗"}))
    )
    with patch("gateway.api_router.chat", side_effect=fake_chat):
        await dialog._process_message(ev)

    assert sent["receive_id"] == "oc_group_1"
    assert sent["receive_id_type"] == "chat_id"


async def test_process_message_session_reuse(monkeypatch):
    """同一 open_id 复用同一 session_id（连续对话）"""
    seen_sids = []

    async def fake_chat(req):
        seen_sids.append(req.session_id)
        return ChatResponse(session_id=req.session_id, reply="ok", routed_agent="service")

    async def fake_send(receive_id, text, receive_id_type="open_id"):
        pass

    monkeypatch.setattr(dialog, "_send_text", fake_send)
    with patch("gateway.api_router.chat", side_effect=fake_chat):
        await dialog._process_message(dialog._extract_event(_mk_event()))
        await dialog._process_message(dialog._extract_event(_mk_event()))

    assert len(seen_sids) == 2
    assert seen_sids[0] == seen_sids[1], "同一用户应复用会话"


async def test_process_message_chat_failure(monkeypatch):
    """Agent 调用失败：重建会话重试，仍失败则回兜底文案"""
    sent = {}

    async def fake_send(receive_id, text, receive_id_type="open_id"):
        sent["text"] = text

    monkeypatch.setattr(dialog, "_send_text", fake_send)
    with patch("gateway.api_router.chat", side_effect=RuntimeError("boom")):
        await dialog._process_message(dialog._extract_event(_mk_event()))

    assert "稍后再试" in sent["text"]


# ── 飞书 open API ──

def _make_client():
    """构造可被 async with 使用的 mock httpx.AsyncClient"""
    client = AsyncMock()
    client.__aenter__.return_value = client
    client.__aexit__.return_value = False
    return client


def _mock_http(responses: list[dict]):
    """构造 mock httpx.AsyncClient：依次返回给定 JSON 响应"""
    client = _make_client()
    client.post.side_effect = responses
    return client


@pytest.mark.asyncio
async def test_get_tenant_token_cache(monkeypatch):
    """token 缓存：两次调用只请求一次"""
    from config.settings import get_settings
    s = get_settings()
    assert s.FEISHU_APP_ID and s.FEISHU_APP_SECRET, "需要 .env.dev 配置飞书应用"

    call_count = 0

    async def fake_post(url, **kwargs):
        nonlocal call_count
        call_count += 1
        return MagicMock(json=lambda: {"code": 0, "tenant_access_token": "t-xxx", "expire": 7200})

    client = _make_client()
    client.post = fake_post
    monkeypatch.setattr(dialog, "_TOKEN_CACHE", {})
    with patch("httpx.AsyncClient", return_value=client):
        token1 = await dialog._get_tenant_token()
        token2 = await dialog._get_tenant_token()

    assert token1 == token2 == "t-xxx"
    assert call_count == 1


@pytest.mark.asyncio
async def test_send_text_payload(monkeypatch):
    """发消息：URL / params / headers / body 正确"""
    captured = {}

    async def fake_post(url, params=None, headers=None, json=None):
        captured.update(url=url, params=params, headers=headers, json=json)
        return MagicMock(json=lambda: {"code": 0, "msg": "ok"})

    client = _make_client()
    client.post = fake_post
    monkeypatch.setattr(dialog, "_TOKEN_CACHE", {"token": "t-xxx", "expire_at": 1e18})
    with patch("httpx.AsyncClient", return_value=client):
        await dialog._send_text("ou_abc", "你好，小E", receive_id_type="open_id")

    assert captured["url"] == dialog._MSG_URL
    assert captured["params"] == {"receive_id_type": "open_id"}
    assert captured["headers"]["Authorization"] == "Bearer t-xxx"
    assert captured["json"]["receive_id"] == "ou_abc"
    assert captured["json"]["msg_type"] == "text"
    assert json.loads(captured["json"]["content"])["text"] == "你好，小E"


@pytest.mark.asyncio
async def test_send_text_error_logged(monkeypatch, caplog):
    """发送失败：记录错误日志，不抛异常"""
    client = _make_client()
    client.post.return_value = MagicMock(
        json=lambda: {"code": 99991663, "msg": "invalid receive_id"}
    )
    monkeypatch.setattr(dialog, "_TOKEN_CACHE", {"token": "t-xxx", "expire_at": 1e18})
    with patch("httpx.AsyncClient", return_value=client):
        await dialog._send_text("ou_bad", "hi")

    assert "发送失败" in caplog.text


# ── 卡片消息（对账报告优化格式） ──

@pytest.mark.asyncio
async def test_send_card_payload(monkeypatch):
    """发卡片：msg_type=interactive，content 含 card JSON"""
    from feishu_sdk import dialog
    import json as _json

    captured = {}

    async def fake_post(url, params=None, headers=None, json=None):
        captured.update(url=url, params=params, headers=headers, json=json)
        return MagicMock(json=lambda: {"code": 0, "msg": "ok"})

    client = _make_client()
    client.post = fake_post
    monkeypatch.setattr(dialog, "_TOKEN_CACHE", {"token": "t-xxx", "expire_at": 1e18})
    card = {"header": {"template": "red", "title": {"tag": "plain_text", "content": "对账"}}}
    with patch("httpx.AsyncClient", return_value=client):
        await dialog.send_card("ou_card", card, receive_id_type="open_id")

    assert captured["url"] == dialog._MSG_URL
    assert captured["params"] == {"receive_id_type": "open_id"}
    assert captured["headers"]["Authorization"] == "Bearer t-xxx"
    assert captured["json"]["receive_id"] == "ou_card"
    assert captured["json"]["msg_type"] == "interactive"
    content = _json.loads(captured["json"]["content"])
    assert content["header"]["template"] == "red"

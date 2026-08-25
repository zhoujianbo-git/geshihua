"""飞书机器人对话承接

链路：飞书长连接收到 im.message.receive_v1 → 校验过滤 → 投递主事件循环
      → 复用 gateway/api_router.chat 跑 Agent → 飞书 open API 回发文本。

跨事件循环说明：
    lark ws 客户端运行在独立子线程事件循环；graph 单例（含 MCP 调度中心）
    绑定首次创建它的 loop。因此所有对话协程必须投递到主 loop 执行
    （server.py startup 时调用 set_main_loop），与 /api/chat 共享同一图实例。
"""
from __future__ import annotations

import asyncio
import json
import time
from typing import Any, Optional

import httpx

from config.log_config import get_logger
from config.settings import get_settings

logger = get_logger("feishu.dialog")

# ──────────────────────────────────────────────
# 主事件循环代理
# ──────────────────────────────────────────────

_main_loop: Optional[asyncio.AbstractEventLoop] = None


def set_main_loop(loop: asyncio.AbstractEventLoop) -> None:
    """设置主事件循环（server startup 时调用）"""
    global _main_loop
    _main_loop = loop
    logger.info("main_loop_set loop=%s", loop)


def _submit(coro: Any) -> None:
    """把协程投递到主 loop 执行（fire-and-forget，异常记录日志）"""
    if _main_loop is None or _main_loop.is_closed():
        logger.warning("main_loop 未设置或已关闭，丢弃对话任务")
        return
    fut = asyncio.run_coroutine_threadsafe(coro, _main_loop)
    fut.add_done_callback(_on_done)


def submit_to_main_loop(coro: Any) -> None:
    """公开投递接口：供 ws 子线程把协程（对话/审批回流等）提交到主事件循环"""
    _submit(coro)


def _on_done(fut: "asyncio.Future") -> None:
    try:
        fut.result()
    except Exception as e:
        logger.error("对话任务执行异常: %s", e, exc_info=True)


# ──────────────────────────────────────────────
# 事件解析与过滤
# ──────────────────────────────────────────────


def _parse_text_content(content: Optional[str]) -> str:
    """解析消息 content（JSON 字符串）中的文本"""
    if not content:
        return ""
    try:
        data = json.loads(content)
        return str(data.get("text", "") or "").strip()
    except (json.JSONDecodeError, AttributeError):
        return content.strip()


def _strip_mentions(text: str, mentions: Optional[list]) -> str:
    """剥离 @mention 占位（如 @_user_1）"""
    if not mentions:
        return text
    for m in mentions:
        key = getattr(m, "key", None)
        if key:
            text = text.replace(f"@{key}", "")
    return text.strip()


def _extract_event(data: Any) -> Optional[dict]:
    """从事件对象提取结构化字段；解析失败返回 None"""
    try:
        header = getattr(data, "header", None)
        event_type = getattr(header, "event_type", "") if header else ""

        event = getattr(data, "event", None)
        if event is None:
            return None

        sender = getattr(event, "sender", None)
        sender_type = getattr(sender, "sender_type", "") if sender else ""
        sender_id = getattr(sender, "sender_id", None) if sender else None
        open_id = getattr(sender_id, "open_id", "") if sender_id else ""

        message = getattr(event, "message", None)
        if message is None:
            return None

        return {
            "event_type": event_type,
            "sender_type": sender_type,
            "open_id": open_id,
            "chat_id": getattr(message, "chat_id", "") or "",
            "chat_type": getattr(message, "chat_type", "") or "",
            "message_type": getattr(message, "message_type", "") or "",
            "content": getattr(message, "content", "") or "",
            "mentions": getattr(message, "mentions", None) or [],
        }
    except Exception as e:
        logger.warning("事件解析失败: %s", e)
        return None


def _should_handle(ev: dict) -> bool:
    """事件过滤：机器人自身消息 / 非文本 / 群聊未@ 都不处理"""
    if ev["sender_type"] == "app":
        logger.debug("机器人自身消息，跳过")
        return False
    if ev["message_type"] != "text":
        logger.info("非文本消息(%s)，跳过", ev["message_type"])
        return False
    if ev["chat_type"] == "group" and not ev["mentions"]:
        logger.debug("群聊未 @ 机器人，跳过")
        return False
    return True


# ──────────────────────────────────────────────
# 飞书 open API（token + 发消息）
# ──────────────────────────────────────────────

_TOKEN_URL = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
_MSG_URL = "https://open.feishu.cn/open-apis/im/v1/messages"
_TOKEN_CACHE: dict[str, Any] = {}


async def get_tenant_token() -> str:
    """获取 tenant_access_token（内存缓存，提前 300s 过期刷新）"""
    now = time.time()
    cached = _TOKEN_CACHE.get("token")
    if cached and _TOKEN_CACHE.get("expire_at", 0) > now + 300:
        return cached

    s = get_settings()
    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.post(
            _TOKEN_URL,
            json={"app_id": s.FEISHU_APP_ID, "app_secret": s.FEISHU_APP_SECRET},
        )
    resp.raise_for_status()
    body = resp.json()
    if body.get("code") != 0:
        raise RuntimeError(
            f"获取 tenant_access_token 失败: code={body.get('code')} msg={body.get('msg')}"
        )
    token = body["tenant_access_token"]
    expire = int(body.get("expire", 7200))
    _TOKEN_CACHE.update({"token": token, "expire_at": now + expire})
    logger.info("tenant_access_token 已刷新，有效期 %ss", expire)
    return token


# 兼容旧引用（测试/历史代码）
_get_tenant_token = get_tenant_token


async def _send_text(receive_id: str, text: str, receive_id_type: str = "open_id") -> None:
    """通过机器人发送文本消息"""
    token = await _get_tenant_token()
    payload = {
        "receive_id": receive_id,
        "msg_type": "text",
        "content": json.dumps({"text": text}, ensure_ascii=False),
    }
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            _MSG_URL,
            params={"receive_id_type": receive_id_type},
            headers={"Authorization": f"Bearer {token}"},
            json=payload,
        )
    body = resp.json()
    if body.get("code") != 0:
        logger.error(
            "飞书消息发送失败: code=%s msg=%s", body.get("code"), body.get("msg")
        )
    else:
        logger.info("飞书消息已发送 receive_id=%s type=%s", receive_id, receive_id_type)


async def send_card(
    receive_id: str,
    card: dict,
    receive_id_type: str = "open_id",
) -> None:
    """通过机器人发送 interactive 卡片消息

    飞书 im/v1/messages 协议：msg_type=interactive，content 直接为卡片 JSON 字符串
    （config/header/elements 结构，不需要 {"card": ...} 包装）。
    发送失败（HTTP 异常或业务码非 0）会抛出 RuntimeError，由调用方降级为文本。
    """
    token = await _get_tenant_token()
    payload = {
        "receive_id": receive_id,
        "msg_type": "interactive",
        "content": json.dumps(card, ensure_ascii=False),
    }
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            _MSG_URL,
            params={"receive_id_type": receive_id_type},
            headers={"Authorization": f"Bearer {token}"},
            json=payload,
        )
    body = resp.json()
    if body.get("code") != 0:
        err_msg = f"code={body.get('code')} msg={body.get('msg')}"
        logger.error("飞书卡片发送失败: %s", err_msg)
        raise RuntimeError(f"飞书卡片发送失败: {err_msg}")
    logger.info("飞书卡片已发送 receive_id=%s type=%s", receive_id, receive_id_type)


# ──────────────────────────────────────────────
# 会话管理（open_id → session_id，进程内）
# ──────────────────────────────────────────────

_openid_sessions: dict[str, str] = {}


def _get_session_id(open_id: str) -> str:
    """取该用户在飞书上的会话 id；不存在或已失效则创建"""
    from gateway.session_mgr import session_mgr

    sid = _openid_sessions.get(open_id)
    if sid and session_mgr.get_session(sid) is not None:
        return sid
    sid = session_mgr.create_session(user_id=open_id)
    _openid_sessions[open_id] = sid
    logger.info("飞书用户新会话 open_id=%s sid=%s", open_id, sid)
    return sid


# ──────────────────────────────────────────────
# 对话处理
# ──────────────────────────────────────────────


async def _process_message(ev: dict) -> None:
    """主 loop 中执行：跑 Agent 并回复"""
    from gateway.api_router import ChatRequest, chat
    from gateway.session_mgr import session_mgr

    open_id = ev["open_id"]
    chat_id = ev.get("chat_id", "")
    chat_type = ev.get("chat_type", "p2p")
    text = _strip_mentions(_parse_text_content(ev["content"]), ev["mentions"])
    if not text:
        logger.info("空文本消息，跳过")
        return

    sid = _get_session_id(open_id)

    # 在调 chat 前，把对话通道信息写入 session.metadata，
    # 供 sync agent 触发 n8n 工作流时取用做异步推送（hil.pause context.dialog_channel）
    state = session_mgr.get_session(sid)
    if state is not None:
        metadata = state.get("metadata") or {}
        metadata["dialog_channel"] = {
            "channel": "feishu_group" if chat_type == "group" else "feishu_p2p",
            "open_id": open_id,
            "chat_id": chat_id,
            "chat_type": chat_type,
        }
        state["metadata"] = metadata
        session_mgr.update_session(sid, state)
        logger.info(
            "dialog_channel_written sid=%s channel=%s",
            sid, metadata["dialog_channel"]["channel"],
        )
    else:
        logger.warning("session 缺失，dialog_channel 未写入 sid=%s", sid)

    try:
        resp = await chat(ChatRequest(session_id=sid, message=text, user_id=open_id))
        reply = resp.reply or "（无回复）"
    except Exception as e:
        # 会话失效等场景：重建会话重试一次
        logger.warning("对话失败，尝试重建会话: %s", e)
        try:
            sid = _get_session_id(open_id)
            resp = await chat(ChatRequest(session_id=sid, message=text, user_id=open_id))
            reply = resp.reply or "（无回复）"
        except Exception as e2:
            logger.error("重建会话后仍失败: %s", e2, exc_info=True)
            reply = "抱歉，我这边出了点问题，请稍后再试。"

    # 群聊回群里，单聊回用户
    if ev["chat_type"] == "group":
        await _send_text(ev["chat_id"], reply, receive_id_type="chat_id")
    else:
        await _send_text(open_id, reply, receive_id_type="open_id")


def handle_message_event(data: Any) -> None:
    """ws 长连接回调入口（子线程调用，同步函数）

    校验通过后把对话协程投递到主事件循环执行。
    """
    ev = _extract_event(data)
    if ev is None:
        return
    if ev["event_type"] and "im.message.receive_v1" not in ev["event_type"]:
        return
    if not _should_handle(ev):
        return
    if not ev["open_id"]:
        logger.warning("缺少 open_id，跳过")
        return
    _submit(_process_message(ev))

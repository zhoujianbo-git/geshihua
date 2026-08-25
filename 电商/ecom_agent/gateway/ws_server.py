"""WebSocket 流式对话端点

端点：/ws
协议：客户端可发纯文本，或 JSON {session_id?, message, user_id?}
     收到回复 JSON {session_id, reply, routed_agent}
     错误推 {"error": "..."}
     发送 "/disconnect" 关闭连接
"""
from __future__ import annotations

import json

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from agents.base_agent import _normalize_msg
from config.log_config import get_logger
from core.graph_registry import get_default_graph
from core.state_schema import EcomState
from gateway.session_mgr import session_mgr

logger = get_logger("gateway.ws")


def _last_assistant(state: EcomState) -> str:
    """从状态中取最后一条 assistant 消息内容"""
    for m in reversed(state.get("messages") or []):
        d = _normalize_msg(m)
        if d["role"] == "assistant":
            return d["content"]
    return ""


def setup_ws(app: FastAPI) -> None:
    """在 app 上注册 WebSocket 端点 /ws"""

    @app.websocket("/ws")
    async def ws_chat(websocket: WebSocket) -> None:
        """WebSocket 流式对话"""
        await websocket.accept()
        logger.info("ws_connected")
        try:
            while True:
                text = await websocket.receive_text()

                # 关闭命令
                if text == "/disconnect":
                    await websocket.close()
                    break

                # 解析消息：兼容纯文本与 JSON
                sid: str | None = None
                message = text
                user_id = "U_WS"
                try:
                    payload = json.loads(text)
                    if isinstance(payload, dict):
                        message = payload.get("message", text)
                        sid = payload.get("session_id")
                        uid = payload.get("user_id")
                        if uid:
                            user_id = uid
                except (json.JSONDecodeError, TypeError):
                    pass

                # 获取或创建会话
                if sid:
                    state = session_mgr.get_session(sid)
                    if state is None:
                        await websocket.send_json({"error": f"session not found: {sid}"})
                        continue
                else:
                    sid = session_mgr.create_session(user_id=user_id)
                    state = session_mgr.get_session(sid)
                    if state is None:
                        await websocket.send_json({"error": "session creation failed"})
                        continue

                # 追加用户消息
                messages = list(state.get("messages") or [])
                messages.append({"role": "user", "content": message})
                state["messages"] = messages

                try:
                    graph = await get_default_graph()
                    new_state = await graph.ainvoke(state)
                except Exception as e:
                    logger.error(f"ws_chat_failed sid={sid}: {e}", exc_info=True)
                    await websocket.send_json({"error": f"chat failed: {e}"})
                    continue

                session_mgr.update_session(sid, new_state)
                reply = _last_assistant(new_state)
                routed = new_state.get("routed_agent")
                await websocket.send_json(
                    {
                        "session_id": sid,
                        "reply": reply,
                        "routed_agent": routed,
                    }
                )
        except WebSocketDisconnect:
            logger.info("ws_disconnected")
        except Exception as e:
            logger.error(f"ws_error: {e}", exc_info=True)
            try:
                await websocket.send_json({"error": str(e)})
            except Exception:
                pass

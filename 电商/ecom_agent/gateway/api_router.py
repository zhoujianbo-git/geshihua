"""API 路由聚合

提供电商 Agent 的 HTTP 接口：
    GET    /api/health              健康检查
    POST   /api/chat                单轮对话（复用 chat_turn 模式跑图）
    GET    /api/sessions            列出所有会话 id（调试）
    DELETE /api/sessions/{sid}      删除会话
    POST   /api/reset/{sid}         重置会话状态（保留 session_id）
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from agents.base_agent import _normalize_msg
from config.log_config import get_logger
from core.graph_registry import get_default_graph
from core.state_schema import EcomState, default_state
from gateway.session_mgr import session_mgr

logger = get_logger("gateway.api")

router = APIRouter(prefix="/api", tags=["ecom"])


class ChatRequest(BaseModel):
    """对话请求体"""

    session_id: Optional[str] = None
    message: str
    user_id: Optional[str] = None


class ChatResponse(BaseModel):
    """对话响应体"""

    session_id: str
    reply: str
    routed_agent: Optional[str] = None


def _last_assistant(state: EcomState) -> str:
    """从状态中取最后一条 assistant 消息内容"""
    for m in reversed(state.get("messages") or []):
        d = _normalize_msg(m)
        if d["role"] == "assistant":
            return d["content"]
    return ""


@router.get("/health")
async def health() -> dict:
    """健康检查"""
    return {"status": "ok"}


@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    """单轮对话：把用户消息加入 state，跑图，返回回复

    若未传 session_id 则创建新会话。
    """
    # 获取或创建会话
    if req.session_id:
        state = session_mgr.get_session(req.session_id)
        if state is None:
            raise HTTPException(
                status_code=404,
                detail=f"session not found: {req.session_id}",
            )
        sid = req.session_id
    else:
        sid = session_mgr.create_session(user_id=req.user_id or "U_API")
        state = session_mgr.get_session(sid)
        if state is None:  # 防御性，正常不会发生
            raise HTTPException(status_code=500, detail="session creation failed")

    logger.info(f"chat_start sid={sid} msg_len={len(req.message)}")

    # 检查是否有已完成的 N8n 审批结果（用户回查场景）
    metadata = state.get("metadata") or {}
    approval = metadata.get("approval_result")
    if approval:
        status = approval.get("status", "")
        result = approval.get("result") or {}
        instance_code = result.get("instance_code", "") if isinstance(result, dict) else ""
        # 从 session.user_id 关联的 context 取订单号（优先用主动推送时存的自然语言）
        reply_stored = metadata.get("approval_result_reply")
        if reply_stored:
            reply = reply_stored
        elif status == "approved":
            reply = (
                f"您的售后申请已审批通过 ✅\n"
                f"审批编号：{instance_code}\n"
                f"退款将按流程处理，如有疑问可随时联系。"
            )
        else:
            reply = (
                f"您的售后申请审批未通过 ❌\n"
                f"审批编号：{instance_code}\n"
                f"如需重新申请或了解详情，请提供订单号联系客服。"
            )
        # 清除审批结果标记 + pending_approval（允许后续重新发起）
        metadata.pop("approval_result", None)
        metadata.pop("pending_approval", None)
        metadata.pop("approval_result_reply", None)
        state["metadata"] = metadata
        # 追加消息历史
        messages = list(state.get("messages") or [])
        messages.append({"role": "user", "content": req.message})
        messages.append({"role": "assistant", "content": reply})
        state["messages"] = messages
        session_mgr.update_session(sid, state)
        logger.info(f"chat_approval_returned sid={sid} status={status}")
        return ChatResponse(session_id=sid, reply=reply, routed_agent="aftersale")

    # 检查是否有已完成的 sync-collect 真实结果（HTTP 用户异步回查场景）
    # sync-collect 回调到达后写入 metadata["sync_real_result"] = reply
    # 飞书用户已在回调到达时被主动推送，无需走这里
    sync_real_result = metadata.get("sync_real_result")
    if sync_real_result:
        # 清除标记（一次性）
        metadata.pop("sync_real_result", None)
        state["metadata"] = metadata
        # 追加消息历史
        messages = list(state.get("messages") or [])
        messages.append({"role": "user", "content": req.message})
        messages.append({"role": "assistant", "content": sync_real_result})
        state["messages"] = messages
        session_mgr.update_session(sid, state)
        logger.info(f"chat_sync_result_returned sid={sid} len={len(sync_real_result)}")
        return ChatResponse(session_id=sid, reply=sync_real_result, routed_agent="sync")

    # 追加用户消息（参考 main.chat_turn 模式）
    messages = list(state.get("messages") or [])
    messages.append({"role": "user", "content": req.message})
    state["messages"] = messages

    try:
        graph = await get_default_graph()
        new_state = await graph.ainvoke(state)
    except Exception as e:
        logger.error(f"chat_invoke_failed sid={sid}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"chat failed: {e}")

    # 持久化新状态
    session_mgr.update_session(sid, new_state)

    reply = _last_assistant(new_state)
    routed = new_state.get("routed_agent")
    logger.info(f"chat_done sid={sid} routed={routed} reply_len={len(reply)}")
    return ChatResponse(session_id=sid, reply=reply, routed_agent=routed)


@router.get("/sessions")
async def list_sessions() -> dict:
    """列出所有会话 id（调试用）"""
    return {"sessions": session_mgr.list_sessions()}


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str) -> dict:
    """删除指定会话"""
    ok = session_mgr.delete_session(session_id)
    if not ok:
        raise HTTPException(
            status_code=404,
            detail=f"session not found: {session_id}",
        )
    return {"deleted": True, "session_id": session_id}


@router.post("/reset/{session_id}")
async def reset_session(session_id: str) -> dict:
    """重置会话状态（保留 session_id，清空消息历史）"""
    state = session_mgr.get_session(session_id)
    if state is None:
        raise HTTPException(
            status_code=404,
            detail=f"session not found: {session_id}",
        )
    user_id = state.get("user_id") or "U_API"
    new_state = default_state(user_id=user_id, session_id=session_id)
    session_mgr.update_session(session_id, new_state)
    return {"reset": True, "session_id": session_id}

import json
import traceback
from typing import Optional
from pydantic import BaseModel
from fastapi import APIRouter, Header
from fastapi.responses import StreamingResponse
from knowledge_agent.services.rag_chain import rag_chat_harness, rag_chat_harness_stream
from knowledge_agent.services.user_store import verify_token

router = APIRouter()


class ChatRequest(BaseModel):
    question: str
    filter_file: Optional[str] = None
    filter_category: Optional[str] = None


@router.post("/chat")
async def chat(req: ChatRequest, authorization: Optional[str] = Header(None)):
    """RAG 知识库问答（Harness 增强版，需登录）"""
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]

    user = verify_token(token)
    if not user:
        return {"code": 401, "msg": "未登录或登录已过期", "data": None}

    try:
        result = rag_chat_harness(
            user_question=req.question,
            filter_file=req.filter_file,
            filter_category=req.filter_category,
            user_id=user["user_id"]
        )
    except Exception as e:
        print(f"问答处理异常：{e}")
        traceback.print_exc()
        result = {
            "user_question": req.question,
            "ai_answer": "抱歉，系统暂时无法处理您的请求，请稍后再试。",
            "reference_docs": []
        }

    return {
        "code": 200,
        "msg": "问答完成",
        "data": result
    }


@router.post("/chat/stream")
async def chat_stream(req: ChatRequest, authorization: Optional[str] = Header(None)):
    """流式 RAG 问答（SSE），逐 token 推送"""
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]

    user = verify_token(token)
    if not user:
        return {"code": 401, "msg": "未登录或登录已过期", "data": None}

    async def event_generator():
        try:
            async for event_type, data in rag_chat_harness_stream(
                user_question=req.question,
                filter_file=req.filter_file,
                filter_category=req.filter_category,
                user_id=user["user_id"]
            ):
                payload = json.dumps({"type": event_type, "data": data}, ensure_ascii=False)
                yield f"data: {payload}\n\n"
        except Exception as e:
            print(f"流式问答异常：{e}")
            traceback.print_exc()
            err = json.dumps({"type": "error", "data": str(e)}, ensure_ascii=False)
            yield f"data: {err}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # Nginx 禁用缓冲
        }
    )

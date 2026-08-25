"""
历史会话 API 路由
"""

from typing import Optional
from fastapi import APIRouter, Header, Query
from knowledge_agent.services.user_store import verify_token
from knowledge_agent.services.history_store import get_user_history

router = APIRouter()


def _get_user(authorization: Optional[str] = Header(None)):
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]
    return verify_token(token)


@router.get("/history/recent")
async def recent_history(
    limit: int = Query(10, ge=1, le=50),
    authorization: Optional[str] = Header(None)
):
    user = _get_user(authorization)
    if not user:
        return {"code": 401, "msg": "未登录", "data": None}
    records = get_user_history(user["user_id"], limit=limit)
    return {"code": 200, "msg": "ok", "data": records}

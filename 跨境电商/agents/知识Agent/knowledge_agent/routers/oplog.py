"""
操作记录 API 路由
"""

from typing import Optional
from fastapi import APIRouter, Query, Header
from knowledge_agent.services.user_store import verify_token
from knowledge_agent.services.operation_log import get_operation_logs

router = APIRouter()


def _get_user(authorization: Optional[str] = Header(None)):
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]
    return verify_token(token)


@router.get("/operation-log")
async def list_operation_logs(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    authorization: Optional[str] = Header(None)
):
    user = _get_user(authorization)
    if not user:
        return {"code": 401, "msg": "未登录", "data": None}
    result = get_operation_logs(limit=limit, offset=offset)
    return {"code": 200, "msg": "ok", "data": result}

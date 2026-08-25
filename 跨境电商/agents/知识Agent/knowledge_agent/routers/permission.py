"""
权限管理 API 路由
"""

from typing import Optional
from pydantic import BaseModel
from fastapi import APIRouter, Header
from knowledge_agent.services.user_store import verify_token
from knowledge_agent.services.permission_store import (
    submit_permission_request,
    approve_permission_request,
    reject_permission_request,
    get_user_approved_categories,
    get_user_all_categories,
    get_pending_requests,
    get_user_requests,
    clean_expired_permissions,
)

router = APIRouter()


class PermissionRequest(BaseModel):
    target_category: str
    data_scope: str = "public"
    reason: str
    expire_hours: int = 24


class ApproveRequest(BaseModel):
    request_id: str


def _get_user(authorization: Optional[str] = Header(None)):
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]
    return verify_token(token)


@router.post("/permission/request")
async def create_permission_request(
    req: PermissionRequest,
    authorization: Optional[str] = Header(None)
):
    user = _get_user(authorization)
    if not user:
        return {"code": 401, "msg": "未登录", "data": None}
    result = submit_permission_request(
        user_id=user["user_id"],
        target_category=req.target_category,
        data_scope=req.data_scope,
        reason=req.reason,
        expire_hours=req.expire_hours
    )
    return {"code": 200, "msg": "申请已提交", "data": result}


@router.post("/permission/approve")
async def approve_request(
    req: ApproveRequest,
    authorization: Optional[str] = Header(None)
):
    user = _get_user(authorization)
    if not user or user.get("role") != "管理员":
        return {"code": 403, "msg": "仅管理员可审批", "data": None}
    result = approve_permission_request(req.request_id, user["user_id"])
    if not result:
        return {"code": 404, "msg": "申请不存在或已处理", "data": None}
    return {"code": 200, "msg": "审批通过", "data": result}


@router.post("/permission/reject")
async def reject_request(
    req: ApproveRequest,
    authorization: Optional[str] = Header(None)
):
    user = _get_user(authorization)
    if not user or user.get("role") != "管理员":
        return {"code": 403, "msg": "仅管理员可审批", "data": None}
    result = reject_permission_request(req.request_id, user["user_id"])
    if not result:
        return {"code": 404, "msg": "申请不存在或已处理", "data": None}
    return {"code": 200, "msg": "已拒绝", "data": result}


@router.get("/permission/pending")
async def list_pending(authorization: Optional[str] = Header(None)):
    user = _get_user(authorization)
    if not user or user.get("role") != "管理员":
        return {"code": 403, "msg": "仅管理员可查看", "data": None}
    clean_expired_permissions()
    return {"code": 200, "msg": "ok", "data": get_pending_requests()}


@router.get("/permission/my")
async def my_requests(authorization: Optional[str] = Header(None)):
    user = _get_user(authorization)
    if not user:
        return {"code": 401, "msg": "未登录", "data": None}
    return {"code": 200, "msg": "ok", "data": get_user_requests(user["user_id"])}


@router.get("/permission/my-categories")
async def my_categories(authorization: Optional[str] = Header(None)):
    user = _get_user(authorization)
    if not user:
        return {"code": 401, "msg": "未登录", "data": None}
    result = get_user_all_categories(user["user_id"], user.get("base_category", []))
    return {"code": 200, "msg": "ok", "data": result}

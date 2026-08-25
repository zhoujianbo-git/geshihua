"""
认证 API 路由
"""

from typing import Optional
from pydantic import BaseModel
from fastapi import APIRouter, Header
from knowledge_agent.services.user_store import (
    register_user, login_user, verify_token, save_user_token
)

router = APIRouter()


class RegisterRequest(BaseModel):
    username: str
    password: str
    display_name: str
    role: str = "员工"


class LoginRequest(BaseModel):
    username: str
    password: str


@router.post("/auth/register")
async def register(req: RegisterRequest):
    ok, msg, data = register_user(
        username=req.username,
        password=req.password,
        display_name=req.display_name,
        role=req.role
    )
    if not ok:
        return {"code": 400, "msg": msg, "data": None}
    save_user_token(data["user_id"], data["token"])
    return {"code": 200, "msg": msg, "data": data}


@router.post("/auth/login")
async def login(req: LoginRequest):
    ok, msg, data = login_user(username=req.username, password=req.password)
    if not ok:
        return {"code": 401, "msg": msg, "data": None}
    save_user_token(data["user_id"], data["token"])
    return {"code": 200, "msg": msg, "data": data}


@router.get("/auth/me")
async def get_current_user(authorization: Optional[str] = Header(None)):
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]
    user = verify_token(token)
    if not user:
        return {"code": 401, "msg": "未登录或登录已过期", "data": None}
    return {"code": 200, "msg": "ok", "data": user}

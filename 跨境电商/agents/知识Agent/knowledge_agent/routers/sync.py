from typing import Optional
from fastapi import APIRouter, Header, HTTPException
from knowledge_agent.services.mq_producer import publish_sync_task
from knowledge_agent.services.user_store import verify_token
from knowledge_agent.services.operation_log import log_operation

router = APIRouter()


def _require_admin(authorization: Optional[str]):
    """校验当前用户是否为管理员，否则抛出 401/403"""
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]
    user = verify_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="未登录或登录已过期")
    if user.get("role") != "管理员":
        raise HTTPException(status_code=403, detail="仅管理员可触发知识库同步")
    return user


@router.post("/sync")
async def sync(authorization: Optional[str] = Header(None)):
    """手动触发知识库增量同步（仅管理员可操作，通过 MQ 串行执行）"""
    _require_admin(authorization)
    try:
        publish_sync_task()
        # 记录操作日志
        log_operation(
            action="sync",
            detail="手动触发知识库增量同步",
            operator=authorization  # simplified
        )
        return {
            "code": 200,
            "msg": "同步任务已提交，正在后台串行处理",
            "data": None
        }
    except Exception as e:
        return {
            "code": 500,
            "msg": f"发布同步任务失败：{e}",
            "data": None
        }

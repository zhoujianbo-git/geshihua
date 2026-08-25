"""鉴权中间件

简单 token 校验：从 X-API-Key header 读 token，与 settings.SERVER_API_KEY 比对。
不接 OAuth。白名单路径不鉴权。
"""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from config.log_config import get_logger
from config.settings import settings

logger = get_logger("gateway.auth")

# 白名单路径（不鉴权）
# 注意：api_router 带 /api 前缀，故 health 实际路径为 /api/health
# /api/n8n/callback 是 N8n 工作流回调，N8n 不带 X-API-Key，需放行
# /api/sync/mock/ 是开发用 mock 数据源，供 N8n HTTP Request 节点拉取，同样放行
WHITELIST_PATHS = {
    "/health", "/api/health", "/docs", "/openapi.json", "/redoc", "/",
    "/api/n8n/callback", "/api/chat",
}
# 控制台前端接口免鉴权（控制台按项目要求免密访问，配通用限流中间件）
WHITELIST_PREFIXES = (
    "/api/sync/mock/",
    "/api/dashboard/",
    "/api/console/",
    "/api/knowledge/",
    "/api/sessions/",
    "/api/reset/",
)


def setup_auth(app: FastAPI) -> None:
    """在 app 上注册鉴权中间件"""

    @app.middleware("http")
    async def auth_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
        path = request.url.path
        # 白名单直接放行
        if path in WHITELIST_PATHS or path.startswith(WHITELIST_PREFIXES):
            return await call_next(request)

        api_key = request.headers.get("X-API-Key", "")
        if api_key != settings.SERVER_API_KEY:
            client_host = request.client.host if request.client else "unknown"
            logger.warning(f"auth_failed path={path} ip={client_host}")
            return JSONResponse(
                status_code=401,
                content={"detail": "invalid api key"},
            )

        return await call_next(request)

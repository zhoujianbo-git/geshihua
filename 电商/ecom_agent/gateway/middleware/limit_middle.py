"""限流中间件

每 IP 每分钟 N 次（默认 60），内存计数，超限返回 429。
"""
from __future__ import annotations

import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from config.log_config import get_logger
from config.settings import settings

logger = get_logger("gateway.limit")

# 白名单路径（不限流）
# 注意：api_router 带 /api 前缀，故 health 实际路径为 /api/health
# /api/n8n/callback 是 N8n 工作流回调，不限流
WHITELIST_PATHS = {
    "/health", "/api/health", "/docs", "/openapi.json", "/redoc", "/",
    "/api/n8n/callback",
}


def setup_limit(app: FastAPI) -> None:
    """在 app 上注册限流中间件"""

    # ip -> [count, window_start_ts]
    counters: dict[str, list] = {}

    @app.middleware("http")
    async def limit_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
        path = request.url.path
        if path in WHITELIST_PATHS:
            return await call_next(request)

        client = request.client
        ip = client.host if client else "unknown"
        now = time.monotonic()
        limit = settings.RATE_LIMIT_PER_MINUTE

        rec = counters.get(ip)
        # 窗口过期或首次访问：重置窗口
        if rec is None or now - rec[1] >= 60:
            counters[ip] = [1, now]
        else:
            rec[0] += 1
            if rec[0] > limit:
                logger.warning(
                    f"rate_limit_exceeded ip={ip} path={path} count={rec[0]}"
                )
                return JSONResponse(
                    status_code=429,
                    content={"detail": "rate limit exceeded"},
                )

        return await call_next(request)

"""日志中间件

记录每个请求的 method/path/status/耗时(ms)，异常也记录。
用 time.perf_counter() 计耗时。
"""
from __future__ import annotations

import time

from fastapi import FastAPI, Request

from config.log_config import get_logger

logger = get_logger("gateway")


def setup_log(app: FastAPI) -> None:
    """在 app 上注册日志中间件"""

    @app.middleware("http")
    async def log_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
        start = time.perf_counter()
        method = request.method
        path = request.url.path
        try:
            response = await call_next(request)
            elapsed_ms = (time.perf_counter() - start) * 1000
            logger.info(
                f"{method} {path} -> {response.status_code} {elapsed_ms:.2f}ms"
            )
            return response
        except Exception as e:
            elapsed_ms = (time.perf_counter() - start) * 1000
            logger.error(
                f"{method} {path} -> EXC {elapsed_ms:.2f}ms: {e}",
                exc_info=True,
            )
            raise

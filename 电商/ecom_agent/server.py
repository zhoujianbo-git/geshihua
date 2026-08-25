"""FastAPI 应用入口

启动电商 Agent 服务：
    - 挂载 api_router + n8n_callback router + ws_server
    - 注册 auth/limit/log 三个中间件
    - startup 预热图（启动 MCP 子进程）
    - shutdown 关闭 dispatch

用法：
    python server.py
    或 uvicorn server:app --host 0.0.0.0 --port 8000
"""
from __future__ import annotations

import asyncio

import uvicorn
from fastapi import FastAPI

from config.log_config import get_logger
from config.settings import settings
from feishu_sdk import start_feishu_ws, stop_feishu_ws
from feishu_sdk.dialog import set_main_loop
from core.graph_registry import get_default_graph, shutdown
from gateway.api_router import router as api_router
from gateway.console_api import router as console_router
from gateway.knowledge_api import router as knowledge_router
from gateway.middleware.auth_middle import setup_auth
from gateway.middleware.limit_middle import setup_limit
from gateway.middleware.log_middle import setup_log
from gateway.n8n_callback_api import router as n8n_router
from gateway.sync_mock_api import router as sync_mock_router
from gateway.ws_server import setup_ws

logger = get_logger("server")

app = FastAPI(title="电商 Agent 服务", version="1.0.0")

# 挂载路由
app.include_router(api_router)
app.include_router(console_router)
app.include_router(knowledge_router)
app.include_router(n8n_router)
app.include_router(sync_mock_router)
setup_ws(app)

# 注册中间件（执行顺序：log -> limit -> auth -> handler）
setup_auth(app)
setup_limit(app)
setup_log(app)


@app.on_event("startup")
async def _startup() -> None:
    """启动时预热图：启动 MCP 子进程"""
    # 注册主事件循环，供飞书对话事件跨线程投递（graph 单例绑定主 loop）
    set_main_loop(asyncio.get_running_loop())

    logger.info("server_startup: 预热图（启动 MCP 子进程）...")
    try:
        await get_default_graph()
        logger.info("server_startup: graph_ready")
    except Exception as e:
        logger.error(f"server_startup: graph_init_failed: {e}", exc_info=True)

    # 启动飞书长连接（审批事件监听）
    logger.info("server_startup: 启动飞书长连接...")
    try:
        start_feishu_ws()
    except Exception as e:
        logger.error(f"server_startup: feishu_ws_failed: {e}", exc_info=True)


@app.on_event("shutdown")
async def _shutdown() -> None:
    """关闭时：关闭 MCP 调度中心"""
    logger.info("server_shutdown: 关闭 dispatch...")
    try:
        await shutdown()
        logger.info("server_shutdown: done")
    except Exception as e:
        logger.error(f"server_shutdown error: {e}", exc_info=True)

    # 停止飞书长连接
    stop_feishu_ws()


if __name__ == "__main__":
    uvicorn.run(
        "server:app",
        host=settings.SERVER_HOST,
        port=settings.SERVER_PORT,
        reload=False,
    )

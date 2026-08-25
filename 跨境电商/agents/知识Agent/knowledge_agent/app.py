from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from knowledge_agent.routers import (
    upload_router, search_router, chat_router, sync_router, feedback_router,
    auth_router, permission_router, history_router
)
from knowledge_agent.routers.oplog import router as oplog_router
from knowledge_agent.routers.mcp import router as mcp_router
from knowledge_agent.services.vector_writer import start_consumer, stop_consumer
from knowledge_agent.services.harness.mcp_init import init_mcp_tools


@asynccontextmanager
async def lifespan(app: FastAPI):
    """FastAPI 生命周期管理：启动/停止 RabbitMQ 消费者 + MCP 工具注册"""
    print("[App] 启动 RabbitMQ 向量库消费者...")
    start_consumer()
    print("[App] 注册 MCP Harness 工具...")
    init_mcp_tools()
    yield
    print("[App] 停止 RabbitMQ 向量库消费者...")
    stop_consumer()


def create_app() -> FastAPI:
    app = FastAPI(
        title="跨境美妆护肤知识Agent服务",
        description="基于 RAG Harness 的企业私有知识库问答服务",
        version="1.1.0",
        lifespan=lifespan,
    )

    # CORS 配置，允许前端开发服务器访问
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:5177", "http://127.0.0.1:5177"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 挂载路由
    app.include_router(upload_router, prefix="/api/v1/knowledge", tags=["knowledge"])
    app.include_router(search_router, prefix="/api/v1/knowledge", tags=["knowledge"])
    app.include_router(chat_router, prefix="/api/v1/knowledge", tags=["knowledge"])
    app.include_router(sync_router, prefix="/api/v1/knowledge", tags=["knowledge"])
    app.include_router(feedback_router, prefix="/api/v1/knowledge", tags=["knowledge"])
    app.include_router(auth_router, prefix="/api/v1/knowledge", tags=["auth"])
    app.include_router(permission_router, prefix="/api/v1/knowledge", tags=["permission"])
    app.include_router(history_router, prefix="/api/v1/knowledge", tags=["history"])
    app.include_router(oplog_router, prefix="/api/v1/knowledge", tags=["operation-log"])
    app.include_router(mcp_router, prefix="/api/v1/knowledge", tags=["mcp"])

    @app.get("/health", tags=["health"])
    def health_check():
        return {"status": "ok", "agent": "knowledge"}

    return app


app = create_app()
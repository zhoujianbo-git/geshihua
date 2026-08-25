# M1 骨架：FastAPI 入口
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings

settings = get_settings()

app = FastAPI(
    title="智能客服工单系统 API",
    version="0.1.0",
    description="企业智能客服工单系统 - 知识库问答 (RAG) + 工单自动化 (Agent)",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS：开发期全开，生产收敛
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["system"])
async def health() -> dict:
    """健康检查"""
    return {
        "status": "ok",
        "app": settings.app_name,
        "env": settings.app_env,
    }


@app.get("/", tags=["system"])
async def root() -> dict:
    return {"service": "cs-backend", "docs": "/docs", "health": "/health"}

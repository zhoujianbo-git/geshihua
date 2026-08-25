"""
采购 Agent FastAPI 应用入口
──────────────────────────────────────────
n8n 架构下的采购 Agent 入口：
  - inventory_router: 库存查询 API
  - procurement_router: 采购订单 CRUD API
  - workflow_router: n8n 工作流代理（查列表/执行历史/激活停用）
  - review_router: 人工审核 API
  - n8n_webhook_router: 供 n8n 流程节点回调的业务端点
"""

import sys
from pathlib import Path
from contextlib import asynccontextmanager

# 将采购Agent根目录加入 Python 路径，解决模块导入问题
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# ── 路由导入 ──
from procurement_agent.routers import inventory_router, procurement_router
from procurement_agent.routers.workflow import router as workflow_router
from procurement_agent.routers.review import router as review_router
from procurement_agent.routers.n8n_webhook import router as n8n_webhook_router
from procurement_agent.routers.finance import router as finance_router
from procurement_agent.routers.feishu_bitable import router as bitable_router
from procurement_agent.routers.custom_trade import router as custom_trade_router

# ── n8n 客户端（用于连接池生命周期管理）──
from procurement_agent.services.n8n_client import n8n_client


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理：启动/关停时的资源清理"""
    # ── 启动时 ──
    # 可在此处执行：自动导入预置工作流到 n8n、检查 n8n 连接等
    yield
    # ── 关停时 ──
    # 关闭 n8n HTTP 连接池
    await n8n_client.close()


def create_app() -> FastAPI:
    app = FastAPI(
        title="采购 Agent 服务 (n8n)",
        description="智能采购管理系统 — 工作流由 n8n 驱动，后端提供业务 API",
        version="2.0.0",
        lifespan=lifespan,
    )

    # ── CORS 配置 ──
    # 允许前端 + n8n 编辑器跨域调用
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",   # frontend-admin 开发服务器
            "http://127.0.0.1:5173",
            "http://localhost:5174",   # 可能的备用端口
            "http://localhost:5177",   # 前端实际运行端口
            "http://127.0.0.1:5177",
            "http://localhost:5678",   # n8n 编辑器（iframe 内嵌）
            "http://127.0.0.1:5678",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── 注册路由 ──
    app.include_router(inventory_router, prefix="/api/v1/procurement", tags=["inventory"])
    app.include_router(procurement_router, prefix="/api/v1/procurement", tags=["procurement"])
    app.include_router(workflow_router)           # n8n 工作流代理
    app.include_router(review_router)             # 人工审核
    app.include_router(n8n_webhook_router)        # n8n 节点回调端点
    app.include_router(finance_router)             # 财务模块（预算校验 + 采购单 + Excel导出）
    app.include_router(bitable_router)             # 飞书多维表格 Webhook 接收
    app.include_router(custom_trade_router)         # 外贸非标定制项目工作流

    @app.get("/health", tags=["health"])
    def health_check():
        """采购 Agent 健康检查"""
        return {"status": "ok", "agent": "procurement", "engine": "n8n"}

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9002)

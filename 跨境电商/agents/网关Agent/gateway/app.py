"""
网关 Agent FastAPI 应用入口
──────────────────────────────────────────
网关层是整个系统的统一入口，职责：
  1. 将前端请求按路由表转发到各后端 Agent
  2. 统一管理 n8n 工作流引擎的 Cookie 认证
  3. 提供 n8n iframe 代理（HTML改写 + 静态资源透传）
  4. 聚合后端服务健康检查

架构位置：
  前端 (5177) → 网关 (9004) → 采购Agent (9002)
                             → 财务Agent (9003)
                             → 知识Agent (9000)
                             → n8n引擎 (5678)
"""

import sys
from pathlib import Path
from contextlib import asynccontextmanager

# 将网关Agent根目录加入 Python 路径
GATEWAY_ROOT = Path(__file__).resolve().parent.parent
if str(GATEWAY_ROOT) not in sys.path:
    sys.path.insert(0, str(GATEWAY_ROOT))

# 项目根目录也需要（用于 dotenv 加载 .env）
PROJECT_ROOT = str(GATEWAY_ROOT.parent.parent)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from gateway.routers.gateway_workflow import router as workflow_router
from gateway.services.gateway_proxy import proxy_request, close_proxy_client
from gateway.services.n8n_session import n8n_session
from gateway.core.gateway_config import gateway_config


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期：启动/关停时的资源管理"""
    # ── 启动时 ──
    print(f"[网关] 启动中... 端口 {gateway_config.PORT}")
    print(f"[网关] n8n 地址: {n8n_session._config.base_url}")
    yield
    # ── 关停时 ──
    await close_proxy_client()   # 关闭全局代理连接池
    await n8n_session.close()    # 关闭 n8n 会话连接池
    print("[网关] 已关闭")


def create_app() -> FastAPI:
    app = FastAPI(
        title="网关 Agent 服务",
        description="统一 API 网关 — 请求转发 + n8n 会话管理 + 服务聚合",
        version="1.0.0",
        lifespan=lifespan,
    )

    # ── CORS 配置 ──
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:5174",
            "http://localhost:5177",
            "http://127.0.0.1:5177",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── 注册网关路由（n8n 工作流操作 + iframe 代理）──
    app.include_router(workflow_router)

    # ── 通用代理路由（Catch-all）──
    # 所有 /api/v1/* 请求如果没被上面的路由匹配，则透传到对应后端
    @app.api_route("/api/v1/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
    async def api_proxy(request: Request, path: str):
        """
        通用 API 代理（Catch-all 路由）
        
        匹配所有 /api/v1/* 请求，根据 gateway_config.ROUTE_MAP
        转发到对应的后端 Agent 服务。
        
        这样前端只需改 baseURL 指向网关，其余接口调用完全不变。
        """
        return await proxy_request(request)

    # ── 网关自身健康检查 ──
    @app.get("/health", tags=["health"])
    async def health():
        return {"status": "ok", "agent": "gateway", "port": gateway_config.PORT}

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=gateway_config.HOST, port=gateway_config.PORT)

"""
财务 Agent FastAPI 应用入口
──────────────────────────────────────────
独立服务于 9003 端口，接收采购审批通过后的全量数据，
通过 n8n 财务工作流驱动：预算校验 → 飞书复核 → 拨款 → 记账 → 归档
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# 项目根目录也加入（用于 config 模块）
_GRAND_ROOT = str(PROJECT_ROOT.parent.parent)
if _GRAND_ROOT not in sys.path:
    sys.path.insert(0, _GRAND_ROOT)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from finance_agent.routers.finance_webhook import router as finance_webhook_router


def create_app() -> FastAPI:
    app = FastAPI(
        title="财务 Agent 服务",
        description="独立财务工作流 — 预算校验、飞书复核、拨款、记账、归档",
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5177",
            "http://127.0.0.1:5177",
            "http://localhost:5678",
            "http://127.0.0.1:5678",
            "http://localhost:9002",
            "http://127.0.0.1:9002",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(finance_webhook_router)

    @app.get("/health", tags=["health"])
    def health_check():
        return {"status": "ok", "agent": "finance", "port": 9003}

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9003)

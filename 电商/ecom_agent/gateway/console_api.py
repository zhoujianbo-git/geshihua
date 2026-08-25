"""控制台接口：dashboard 概览/agents + console settings + 保底空壳

对接前端 useConsoleData（Promise.all 调 8 接口，任一 404 全失败）。
真实数据：overview / agents / settings；保底空壳：sync/reconcile/aftersale/risk。
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter

from config.log_config import get_logger
from config.path_config import STORAGE_DIR, STORAGE_KNOWLEDGE_DIR
from config.settings import settings
from core.human_in_loop import default_hil
from feishu_sdk.ws_client import get_ws_status
from gateway.session_mgr import session_mgr

logger = get_logger("gateway.console")

router = APIRouter(prefix="/api", tags=["console"])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# 6 个 Agent 静态映射（id=graph_registry 节点名，name=中文展示，description=职责，kind=意图标签）
_AGENTS = [
    {"id": "router", "name": "路由", "description": "意图识别与意图分流", "kind": "router"},
    {"id": "service", "name": "客服", "description": "商品咨询、推荐、库存查询、FAQ 问答、闲聊", "kind": "service"},
    {"id": "order_query", "name": "订单查询", "description": "查询订单状态与物流进度", "kind": "order_query"},
    {"id": "aftersale", "name": "售后", "description": "退换货政策解答与售后工单创建", "kind": "aftersale"},
    {"id": "risk_control", "name": "风控", "description": "大额订单风险提示与人工复核触发", "kind": "risk_control"},
    {"id": "sync", "name": "同步", "description": "跨境数据同步对账与运营数据查询", "kind": "sync"},
]


def _metrics() -> dict[str, Any]:
    """从 SQLite 聚合今日运营指标，无数据则 0/None"""
    try:
        from business.sync_data.db import get_db_session
        from business.sync_data.models import (
            ReconcileDiffRecord,
            SyncAdSpend,
            SyncOrder,
        )

        today = date.today()
        tomorrow = today + timedelta(days=1)
        s = get_db_session()
        orders = (
            s.query(SyncOrder)
            .filter(SyncOrder.order_time >= today, SyncOrder.order_time < tomorrow)
            .all()
        )
        ad_spends = (
            s.query(SyncAdSpend)
            .filter(SyncAdSpend.spend_date >= today, SyncAdSpend.spend_date < tomorrow)
            .all()
        )
        diffs = (
            s.query(ReconcileDiffRecord)
            .order_by(ReconcileDiffRecord.created_at.desc())
            .limit(100)
            .all()
        )
        s.close()
        total_sales = sum(o.amount for o in orders)
        total_ad = sum(a.spend for a in ad_spends)
        roas = round(total_sales / total_ad, 2) if total_ad else None
        high = sum(1 for d in diffs if d.severity == "high")
        last_diff = diffs[0] if diffs else None
        last_sync = last_diff.created_at.isoformat() if last_diff else None
        return {
            "today_orders": len(orders),
            "today_sales": round(total_sales, 2),
            "ad_spend": round(total_ad, 2),
            "roas": roas,
            "reconcile_diffs": len(diffs),
            "high_severity_diffs": high,
            "last_sync_at": last_sync,
        }
    except Exception as e:
        logger.warning("metrics query failed: %s", e)
        return {
            "today_orders": 0,
            "today_sales": 0.0,
            "ad_spend": 0.0,
            "roas": None,
            "reconcile_diffs": 0,
            "high_severity_diffs": 0,
            "last_sync_at": None,
        }


def _pending_interventions() -> list[dict[str, Any]]:
    """hil 待处理介入 → 前端 Intervention（转 ISO + actionable）"""
    try:
        items: list[dict[str, Any]] = []
        for r in default_hil.list_pending():
            d = r.to_dict()
            items.append(
                {
                    "id": d["id"],
                    "reason": d["reason"],
                    "thread_id": d["thread_id"],
                    "status": d["status"],
                    "created_at": datetime.fromtimestamp(
                        d["created_at"], tz=timezone.utc
                    ).isoformat(),
                    "resolved_at": (
                        datetime.fromtimestamp(d["resolved_at"], tz=timezone.utc).isoformat()
                        if d["resolved_at"]
                        else None
                    ),
                    "review_comment": d["review_comment"],
                    "context": d["context"],
                    "actionable": d["status"] == "pending",
                }
            )
        return items
    except Exception as e:
        logger.warning("pending interventions failed: %s", e)
        return []


@router.get("/dashboard/overview")
async def overview() -> dict:
    return {
        "generated_at": _now(),
        "service": {
            "status": "ok",
            "port": settings.SERVER_PORT,
            "active_sessions": len(session_mgr.list_sessions()),
        },
        "feishu": get_ws_status(),
        "metrics": _metrics(),
        "pending_interventions": _pending_interventions(),
    }


@router.get("/dashboard/agents")
async def agents() -> dict:
    return {"items": [dict(a) for a in _AGENTS]}


@router.get("/console/settings")
async def console_settings() -> dict:
    db_path = STORAGE_DIR / "sync_data.db"
    return {
        "generated_at": _now(),
        "environment": settings.APP_ENV,
        "service": {"host": settings.SERVER_HOST, "port": settings.SERVER_PORT},
        "feishu": get_ws_status(),
        "llm": {
            "configured": bool(settings.DEEPSEEK_API_KEY),
            "provider": "deepseek",
            "model": settings.LLM_MODEL,
            "origin": settings.LLM_BASE_URL,
        },
        "n8n": {
            "configured": bool(settings.N8N_HOST),
            "origin": settings.N8N_HOST,
            "callback_configured": bool(settings.N8N_CALLBACK),
        },
        "storage": {
            "database": str(db_path),
            "database_exists": db_path.exists(),
            "knowledge_directory": str(STORAGE_KNOWLEDGE_DIR),
            "knowledge_directory_exists": STORAGE_KNOWLEDGE_DIR.exists(),
        },
        "sources": [],
    }


# 保底空壳（让 useConsoleData 的 Promise.all 不失败；真实数据后续补）
@router.get("/console/sync")
async def console_sync() -> dict:
    return {
        "generated_at": _now(),
        "summary": {"orders": 0, "payments": 0, "ad_spends": 0, "differences": 0},
        "sources": [],
        "items": [],
    }


@router.get("/console/reconcile")
async def console_reconcile() -> dict:
    return {
        "generated_at": _now(),
        "summary": {"total": 0, "high": 0, "medium": 0, "low": 0},
        "sources": [],
        "items": [],
    }


@router.get("/console/aftersale")
async def console_aftersale() -> dict:
    return {
        "generated_at": _now(),
        "summary": {"total": 0, "pending": 0, "approved": 0, "rejected": 0},
        "items": [],
    }


@router.get("/console/risk")
async def console_risk() -> dict:
    return {
        "generated_at": _now(),
        "summary": {"total": 0, "high": 0, "medium": 0},
        "items": [],
    }

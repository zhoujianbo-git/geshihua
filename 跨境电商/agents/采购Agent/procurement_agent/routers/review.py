"""
人工审核 — API 路由（连接 MySQL）
"""

import logging
import os
from fastapi import APIRouter, BackgroundTasks
from fastapi.responses import HTMLResponse
from typing import List, Optional
from pydantic import BaseModel

from procurement_agent.services.review_service import review_service
from procurement_agent.routers.n8n_webhook import review_callback, ReviewCallbackRequest

router = APIRouter(prefix="/api/v1/procurement/review", tags=["人工审核"])
logger = logging.getLogger("procurement_review")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

# 采购详情按钮的公开访问地址（飞书卡片内可直接打开）
PUBLIC_BACKEND_URL = os.getenv("PUBLIC_BACKEND_URL", "http://localhost:9004")


def _extract_card_action(payload: dict) -> dict:
    action = payload.get("action") or payload.get("event", {}).get("action") or {}
    value = action.get("value") or payload.get("value") or {}
    return value if isinstance(value, dict) else {}


def _procurement_result_card(review_id: str, content: str) -> dict:
    return {
        "config": {"wide_screen_mode": True},
        "header": {
            "template": "green",
            "title": {"tag": "plain_text", "content": f"采购审核已通过 - {review_id}"},
        },
        "elements": [
            {"tag": "div", "text": {"tag": "lark_md", "content": f"**审核单号：** {review_id}\n{content}"}},
            {
                "tag": "action",
                "actions": [
                    {
                        "tag": "button",
                        "text": {"tag": "plain_text", "content": "📝 查看采购详情"},
                        "type": "default",
                        "url": f"{PUBLIC_BACKEND_URL}/api/v1/procurement/review/detail-page?review_id={review_id}",
                    },
                ],
            },
        ],
    }


async def _run_review_callback(req: ReviewCallbackRequest) -> None:
    """后台执行审核回调，避免页面等待 Excel/采购单/财务等下游步骤。"""
    try:
        result = await review_callback(req)
        code = result.get("code") if isinstance(result, dict) else None
        if code == 200:
            logger.info("[采购审核] 后台回调完成: review_id=%s", req.review_id)
        else:
            logger.warning("[采购审核] 后台回调返回非成功: review_id=%s result=%s", req.review_id, result)
    except Exception:
        logger.exception("[采购审核] 后台回调异常: review_id=%s", req.review_id)


# ── 数据模型 ─────────────────────────────────────────

class ApproveRequest(BaseModel):
    """审批请求"""
    review_id: str
    approver: str
    comment: str = ""


class RejectRequest(BaseModel):
    """拒绝请求"""
    review_id: str
    approver: str
    reason: str = ""


class ModifyQuantityRequest(BaseModel):
    """修改采购量请求"""
    review_id: str
    sku: str
    new_quantity: int
    reason: str = ""


class BatchApproveRequest(BaseModel):
    """批量审批请求"""
    review_ids: List[str]
    approver: str


# ── API 接口 ─────────────────────────────────────────

@router.get("/list")
async def get_review_list(status: str = "pending"):
    """获取待审核列表"""
    data = await review_service.list_pending_reviews(status)
    return {"code": 200, "data": data, "total": len(data)}


@router.get("/detail/{review_id}")
async def get_review_detail(review_id: str):
    """获取审核详情（含明细）"""
    data = await review_service.get_review_detail(review_id)
    if data:
        return {"code": 200, "data": data}
    return {"code": 404, "msg": "审核记录不存在"}


@router.post("/modify")
async def modify_quantity(req: ModifyQuantityRequest):
    """人工修改AI建议的采购量"""
    ok, msg = await review_service.update_suggested_quantity(
        req.review_id, req.sku, req.new_quantity, req.reason
    )
    return {"code": 200 if ok else 400, "msg": msg}


@router.post("/approve")
async def approve(req: ApproveRequest, background_tasks: BackgroundTasks):
    """审批通过，回调放到后台执行，避免页面等待完整下游流程。"""
    background_tasks.add_task(_run_review_callback, ReviewCallbackRequest(
        review_id=req.review_id,
        status="approved",
        approver=req.approver,
        comment=req.comment,
    ))
    return {
        "code": 200,
        "msg": "已通过，采购单和财务复核将在后台继续执行",
        "data": {"background": True, "feishu": None},
    }


@router.post("/reject")
async def reject(req: RejectRequest):
    """审批驳回，统一走 review_callback，避免重复更新和重复通知"""
    try:
        downstream_result = await review_callback(ReviewCallbackRequest(
            review_id=req.review_id,
            status="rejected",
            approver=req.approver,
            comment=req.reason,
        ))
    except Exception as exc:
        downstream_result = {"code": 500, "msg": f"驳回回调异常: {exc}"}

    code = downstream_result.get("code", 500) if isinstance(downstream_result, dict) else 500
    msg = downstream_result.get("msg", "已拒绝" if code == 200 else "驳回失败") if isinstance(downstream_result, dict) else "驳回失败"
    feishu_result = None
    if code == 200 and isinstance(downstream_result.get("data"), dict):
        cb_feishu = downstream_result["data"].get("feishu_result")
        feishu_result = {"card": cb_feishu} if cb_feishu else None
    return {
        "code": code,
        "msg": msg,
        "data": {"feishu": feishu_result, "downstream": downstream_result}
    }


@router.get("/confirm")
async def confirm_by_url(review_id: str = "", approver: str = "采购主管"):
    """旧卡片兼容入口：审批通过后不再需要确认下单，财务复核由系统自动触发"""
    if not review_id:
        return HTMLResponse("<h2>缺少审核单号</h2>", status_code=400)
    try:
        detail = await review_service.get_review_detail(review_id)
        if not detail:
            return HTMLResponse(f"<h2>未找到审核单 {review_id}</h2>", status_code=404)
        items = detail.get("items", [])
        total_qty = sum((it.get("human_modified_qty") or it.get("ai_suggested_qty") or 0) for it in items)
        html = f"""
        <html><head><meta charset="utf-8"><title>采购确认</title>
        <style>body{{font-family:sans-serif;max-width:520px;margin:60px auto;padding:24px;}}
        .ok{{color:#16a34a;font-size:20px;font-weight:bold;}}</style></head>
        <body><h2 class="ok">✅ 采购已通过</h2>
        <p>审核单号：<b>{review_id}</b></p><p>采购总件数：<b>{total_qty}</b> 件</p>
        <p>采购单已生成，财务复核已由系统自动触发。</p>
        <p><small>本页面用于旧卡片兼容，无需再次确认。</small></p></body></html>"""
        return HTMLResponse(html)
    except Exception as e:
        return HTMLResponse(f"<h2>查询审核单失败：{e}</h2>", status_code=500)


@router.get("/detail-page")
async def detail_page(review_id: str = ""):
    """卡片按钮 URL 跳转：查看采购详情（简单 HTML 页面）"""
    if not review_id:
        return HTMLResponse("<h2>缺少审核单号</h2>", status_code=400)
    detail = await review_service.get_review_detail(review_id)
    if not detail:
        return HTMLResponse(f"<h2>未找到审核单 {review_id}</h2>", status_code=404)
    items = detail.get("items", [])
    rows = "".join(
        f"<tr><td>{it.get('sku','')}</td><td>{it.get('sku_name','')}</td>"
        f"<td>{it.get('current_stock',0)}</td><td>{it.get('ai_suggested_qty',0)}</td>"
        f"<td>{it.get('human_modified_qty') or it.get('ai_suggested_qty',0)}</td></tr>"
        for it in items
    )
    html = f"""
    <html><head><meta charset="utf-8"><title>采购审核详情</title>
    <style>body{{font-family:sans-serif;max-width:760px;margin:40px auto;padding:20px;}}
    table{{border-collapse:collapse;width:100%;}} th,td{{border:1px solid #ddd;padding:8px;text-align:left;}}
    th{{background:#f5f5f5;}}</style></head>
    <body><h2>采购审核详情 — {review_id}</h2>
    <p>状态：<b>{detail.get('status','')}</b> | 审批人：{detail.get('approver','-')} | 总数量：{detail.get('total_final_qty',0)} 件</p>
    <table><tr><th>SKU</th><th>商品</th><th>当前库存</th><th>AI建议</th><th>最终采购</th></tr>{rows}</table>
    <p><small>完整操作请在管理后台（localhost:5177）进行。</small></p></body></html>"""
    return HTMLResponse(html)


@router.post("/feishu/card-callback")
async def feishu_card_callback(payload: dict):
    if payload.get("challenge"):
        return {"challenge": payload.get("challenge")}

    value = _extract_card_action(payload)
    action = value.get("action")
    review_id = value.get("review_id", "")
    approver = value.get("approver", "采购主管")

    if not review_id:
        return {"toast": {"type": "error", "content": "缺少审核单号，无法处理。"}}

    if action == "procurement_detail":
        return {
            "toast": {"type": "info", "content": "请在系统采购记录页查看完整明细。"},
            "card": _procurement_result_card(review_id, "采购详情请在系统采购记录页查看。"),
        }

    if action != "procurement_confirm":
        return {"toast": {"type": "error", "content": "未知操作，无法处理。"}}

    detail = await review_service.get_review_detail(review_id)
    if not detail:
        return {"toast": {"type": "error", "content": f"未找到审核单 {review_id}。"}}

    items = detail.get("items", [])
    total_qty = sum((item.get("human_modified_qty") or item.get("ai_suggested_qty") or 0) for item in items)
    content = (
        f"采购单已生成，财务复核已由系统自动触发。\n"
        f"**采购总件数：** {total_qty}"
    )
    return {
        "toast": {"type": "success", "content": "当前审核单已进入财务复核流程。"},
        "card": _procurement_result_card(review_id, content),
    }


@router.post("/batch-approve")
async def batch_approve(req: BatchApproveRequest):
    """批量审批通过，逐单走完整回调，避免只改状态不触发下游"""
    success = []
    failed = []
    for review_id in req.review_ids:
        try:
            result = await review_callback(ReviewCallbackRequest(
                review_id=review_id,
                status="approved",
                approver=req.approver,
                comment="批量审批通过",
            ))
            if isinstance(result, dict) and result.get("code") == 200:
                data = result.get("data", {})
                success.append({
                    "review_id": review_id,
                    "already_processed": data.get("already_processed", False) if isinstance(data, dict) else False,
                })
            else:
                failed.append({
                    "review_id": review_id,
                    "msg": result.get("msg", "审批失败") if isinstance(result, dict) else "审批失败",
                })
        except Exception as exc:
            failed.append({"review_id": review_id, "msg": str(exc)})
    return {
        "code": 200,
        "data": {"success": success, "failed": failed},
        "msg": "批量审批完成",
    }

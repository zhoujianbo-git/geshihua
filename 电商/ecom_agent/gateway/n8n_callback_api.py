"""N8n 回调接口

接收 n8n 工作流回调，接通 HumanInLoop 唤醒 + 审批结果存入 session + 推送飞书售后群。

sync-collect 工作流回调：唤醒 intervention + 跑对账 + LLM 解读 + 按对话通道推送真实结果。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

import httpx
from fastapi import APIRouter
from pydantic import BaseModel

from business.reconcile.ad_roas import AdRoasReconciler
from business.reconcile.order_vs_payment import OrderVsPaymentReconciler
from config.log_config import get_logger
from config.settings import settings
from core.human_in_loop import default_hil
from feishu_sdk.alert import (
    _generate_llm_summary,
    build_sync_report,
    build_sync_report_reply,
    save_diffs,
)
from gateway.session_mgr import session_mgr

logger = get_logger("gateway.n8n")

router = APIRouter(prefix="/api/n8n", tags=["n8n"])


class N8nCallback(BaseModel):
    """n8n 回调请求体"""

    workflow_id: str
    thread_id: Optional[str] = None
    intervention_id: Optional[str] = None
    status: str  # approved / rejected
    result: Optional[dict[str, Any]] = None


async def push_feishu(message: str) -> None:
    """推送文本消息到飞书售后群机器人

    飞书自定义机器人 webhook 协议：msg_type=text + content.text
    """
    url = settings.FEISHU_WEBHOOK_URL
    if not url:
        logger.warning("feishu_webhook_url_not_configured skip push")
        return

    payload = {
        "msg_type": "text",
        "content": {"text": message},
    }
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(url, json=payload)
            logger.info(
                f"feishu_push status={resp.status_code} body={resp.text[:200]}"
            )
            if resp.status_code >= 400:
                logger.error(f"feishu_push_failed status={resp.status_code}")
    except Exception as e:
        logger.error(f"feishu_push_exception: {e}")


def _format_feishu_message(payload: N8nCallback) -> str:
    """构造飞书推送消息文本"""
    lines = [
        "【售后工单审批通知】",
        f"审批编号：{payload.intervention_id or '-'}",
        f"工作流：{payload.workflow_id}",
        f"审批结果：{'通过 ✅' if payload.status == 'approved' else '拒绝 ❌'}",
    ]
    if payload.result:
        for k, v in payload.result.items():
            lines.append(f"{k}：{v}")
    if payload.thread_id:
        lines.append(f"会话：{payload.thread_id}")
    return "\n".join(lines)


async def _push_by_channel(
    dialog_channel: dict,
    reply: str,
    session_id: str,
    card: Optional[dict] = None,
) -> None:
    """按对话通道把真实结果推送给原对话窗口

    - feishu_p2p:  dialog 发卡片（失败降级文本）→ 私聊推送
    - feishu_group: dialog 发卡片（失败降级文本）→ 群聊推送
    - http / 其他: 写 session.metadata["sync_real_result"]，下次 /chat 时回查返回
    """
    channel = dialog_channel.get("channel", "http")

    async def _push_feishu(receive_id: str, receive_id_type: str) -> None:
        """卡片优先，失败降级为文本"""
        from feishu_sdk.dialog import send_card
        from feishu_sdk.dialog import _send_text as send_text

        if card:
            try:
                await send_card(receive_id, card, receive_id_type=receive_id_type)
                logger.info(
                    f"sync_result_pushed channel={channel} card=1 {receive_id_type}={receive_id}"
                )
                return
            except Exception as e:
                logger.error(f"send_card failed, fallback to text: {e}")
        await send_text(receive_id, reply, receive_id_type=receive_id_type)
        logger.info(
            f"sync_result_pushed channel={channel} card=0 {receive_id_type}={receive_id} len={len(reply)}"
        )

    if channel == "feishu_p2p":
        open_id = dialog_channel.get("open_id", "")
        if not open_id:
            logger.warning("feishu_p2p channel missing open_id, skip push")
            return
        try:
            await _push_feishu(open_id, "open_id")
        except Exception as e:
            logger.error(f"push_to_feishu_p2p failed: {e}", exc_info=True)

    elif channel == "feishu_group":
        chat_id = dialog_channel.get("chat_id", "")
        if not chat_id:
            logger.warning("feishu_group channel missing chat_id, skip push")
            return
        try:
            await _push_feishu(chat_id, "chat_id")
        except Exception as e:
            logger.error(f"push_to_feishu_group failed: {e}", exc_info=True)

    else:  # http / 其他
        if not session_id:
            logger.warning("http channel missing session_id, skip metadata write")
            return
        state = session_mgr.get_session(session_id)
        if state is None:
            logger.warning(f"session_not_found sid={session_id}, skip metadata write")
            return
        metadata = state.get("metadata") or {}
        metadata["sync_real_result"] = reply
        state["metadata"] = metadata
        session_mgr.update_session(session_id, state)
        logger.info(f"sync_result_stored sid={session_id} len={len(reply)}")


@router.post("/callback")
async def callback(payload: N8nCallback) -> dict:
    """接收 n8n 工作流回调

    1. 若有 intervention_id，调 HumanInLoop.resume 唤醒审批
    2. 若有 thread_id，把审批结果存入对应 session 供用户查询
    3. 推送审批结果到飞书售后群机器人
    """
    logger.info(
        f"n8n_callback workflow_id={payload.workflow_id} "
        f"thread_id={payload.thread_id} intervention_id={payload.intervention_id} "
        f"status={payload.status}"
    )
    if payload.result:
        logger.info(f"n8n_callback orders={len(payload.result.get('orders',[]))} payments={len(payload.result.get('payments',[]))} ad_spends={len(payload.result.get('ad_spends',[]))}")
        logger.info(f"n8n_callback result_keys={list(payload.result.keys())} result_preview={str(payload.result)[:500]}")

    # M5 sync 工作流回调：唤醒 intervention + 跑对账 + LLM 解读 + 按通道推送真实结果
    if payload.workflow_id == "sync-collect" and payload.intervention_id:
        req = default_hil.get(payload.intervention_id)
        if req is None:
            logger.warning(f"intervention not found: {payload.intervention_id}")
            return {"status": "error", "msg": "intervention not found"}

        # 唤醒 intervention（标记 APPROVED/REJECTED）
        default_hil.resume(
            payload.intervention_id,
            approved=payload.status == "approved",
            comment="sync_callback",
        )

        # 从 intervention context 取出 sync_agent 触发时塞入的通道信息 + target_day
        ctx = req.context or {}
        target_day_str = ctx.get("target_day", "")
        dialog_channel = ctx.get("dialog_channel") or {"channel": "http"}
        session_id = ctx.get("session_id") or payload.thread_id or ""

        if not target_day_str:
            logger.error(
                f"sync_callback missing target_day intervention_id={payload.intervention_id}"
            )
            return {"status": "error", "msg": "missing target_day in context"}

        try:
            target_day = datetime.strptime(target_day_str, "%Y-%m-%d").date()
        except ValueError as e:
            logger.error(
                f"sync_callback invalid target_day={target_day_str} ({e})"
            )
            return {"status": "error", "msg": f"invalid target_day: {target_day_str}"}

        # n8n 回调真实数据
        result = payload.result or {}
        orders_raw = result.get("orders", [])
        payments_raw = result.get("payments", [])
        ad_spends_raw = result.get("ad_spends", [])

        logger.info(
            f"sync_callback_reconcile intervention_id={payload.intervention_id} "
            f"target_day={target_day} orders={len(orders_raw)} "
            f"payments={len(payments_raw)} ad_spends={len(ad_spends_raw)}"
        )

        # 跑对账引擎
        order_diffs = OrderVsPaymentReconciler().reconcile(orders_raw, payments_raw)
        ad_diffs = AdRoasReconciler().reconcile(ad_spends_raw, orders_raw)
        all_diffs = order_diffs + ad_diffs

        # 业务数据落库（打通查询/解释闭环：触发对账后数据可查）
        from business.sync_data.store import store_sync_data
        try:
            stored = store_sync_data(orders_raw, payments_raw, ad_spends_raw, day=target_day)
            logger.info(f"sync_data_stored counts={stored}")
        except Exception as e:
            logger.error(f"store_sync_data failed: {e}", exc_info=True)

        # 自动写飞书多维表格台账（统一数据同步流程：不再走人工审批；
        # 未配置 app_token/table_id 时静默跳过，不影响主流程）
        from feishu_sdk.ledger import write_ledger
        try:
            await write_ledger(orders_raw, day=target_day)
        except Exception as e:
            logger.error(f"write_ledger failed: {e}", exc_info=True)

        # 落库
        try:
            save_diffs(all_diffs)
        except Exception as e:
            logger.error(f"save_diffs failed: {e}", exc_info=True)

        # 构造完整对账报告（文本 + 飞书卡片，不推售后群 webhook，
        # 由 dialog 按通道推送到原对话窗口：飞书发卡片，HTTP 存文本）
        card: Optional[dict] = None
        try:
            report = await build_sync_report(
                orders_raw, payments_raw, ad_spends_raw, all_diffs, day=target_day
            )
            reply = report["text"]
            card = report.get("card")
        except Exception as e:
            logger.error(f"build_sync_report failed: {e}", exc_info=True)
            # 降级为简短统计摘要
            high_count = sum(1 for d in all_diffs if d.severity == "high")
            medium_count = sum(1 for d in all_diffs if d.severity == "medium")
            reply = (
                f"【{target_day} 对账已完成 ✅】\n"
                f"订单数：{len(orders_raw)}\n"
                f"支付笔数：{len(payments_raw)}\n"
                f"广告花费条数：{len(ad_spends_raw)}\n"
                f"差异总数：{len(all_diffs)}（high {high_count}，medium {medium_count}）"
            )

        # 按对话通道推送真实结果（飞书私聊/群聊由 dialog 发卡片/文本，
        # HTTP /api/chat 写 metadata["sync_real_result"] 下次对话回查）
        await _push_by_channel(dialog_channel, reply, session_id, card=card)

        logger.info(
            f"sync_callback_done intervention_id={payload.intervention_id} "
            f"channel={dialog_channel.get('channel', 'http')} "
            f"diffs={len(all_diffs)} reply_len={len(reply)}"
        )
        return {
            "status": "ok",
            "woken": payload.intervention_id,
            "channel": dialog_channel.get("channel", "http"),
            "diffs_count": len(all_diffs),
        }

    # 1. 接通 HumanInLoop 唤醒
    if payload.intervention_id:
        try:
            req = default_hil.resume(
                payload.intervention_id,
                approved=(payload.status == "approved"),
                comment=str(payload.result or ""),
            )
            logger.info(
                f"hil_resumed intervention_id={payload.intervention_id} "
                f"status={req.status}"
            )
        except Exception as e:
            logger.error(f"hil_resume_failed intervention_id={payload.intervention_id}: {e}")

    # 2. 存审批结果到 session（供用户下次 /chat 查询）
    if payload.thread_id:
        state = session_mgr.get_session(payload.thread_id)
        if state is not None:
            metadata = state.get("metadata") or {}
            metadata["approval_result"] = {
                "intervention_id": payload.intervention_id,
                "workflow_id": payload.workflow_id,
                "status": payload.status,
                "result": payload.result,
            }
            state["metadata"] = metadata
            session_mgr.update_session(payload.thread_id, state)
            logger.info(f"approval_result_stored sid={payload.thread_id}")
        else:
            logger.warning(f"session_not_found for thread_id={payload.thread_id}")

    # 3. 推送飞书售后群
    try:
        await push_feishu(_format_feishu_message(payload))
    except Exception as e:
        logger.error(f"feishu_push_call_failed: {e}")

    return {"received": True}

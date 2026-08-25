"""飞书审批 API 封装（方案 B：后端直连，替代 n8n 审批工作流）

两个能力：
1. create_approval_instance：创建审批实例（POST /open-apis/approval/v4/instances）
   —— 售后 Agent 发起工单时调用，替代原 n8n.trigger_workflow("aftersale-ticket")
2. resolve_approval：审批事件回流处理
   —— 长连接收到 approval.instance.status.changed.v4 后调用：
      按 instance_code 反查 intervention → hil.resume → 写 session → 推售后群

依赖配置（.env.dev）：
    FEISHU_APPROVAL_CODE       审批定义编码（必填，开放平台「审批」创建）
    FEISHU_APPROVER_OPEN_ID    指定审批人（可选，默认审批定义的流程）
"""
from __future__ import annotations

import json
from typing import Any, Optional

import httpx

from config.log_config import get_logger
from config.settings import get_settings
from core.exceptions import ApprovalError
from feishu_sdk.dialog import get_tenant_token

logger = get_logger("feishu.approval")

# 创建审批实例 API
_APPROVAL_CREATE_URL = "https://open.feishu.cn/open-apis/approval/v4/instances"
# 查询审批实例详情 API
_APPROVAL_GET_URL = "https://open.feishu.cn/open-apis/approval/v4/instances/{instance_code}"

# 审批事件状态枚举（飞书 approval.instance.status.changed.v4）：
#   PENDING(创建时推送) / APPROVED / REJECTED / CANCELED / DELETED / REVERTED / OVERTIME_CLOSE / OVERTIME_RECOVER
# 只处理"已通过"作为批准，其余终止态视为未通过；非终止态（PENDING 等）跳过，
# 避免审批刚创建推送的 PENDING 事件被误判为拒绝
_APPROVED_STATES = ("APPROVED", "PASS", "TRANSFERRED")
# 非终止状态：收到这些状态的事件不改变 intervention 结果
_NON_TERMINAL_STATES = ("PENDING", "APPROVING", "IN_PROGRESS")

# 默认表单模板（控件 ID 需与开放平台审批定义保持一致，可在 .env 覆写）
_DEFAULT_FORM = {"reason": "", "amount": "", "order_id": ""}


async def create_approval_instance(
    *,
    approval_code: str,
    user_id: str,
    reason: str,
    amount: Optional[str] = None,
    order_id: Optional[str] = None,
) -> str:
    """创建飞书审批实例，返回 instance_code

    Args:
        approval_code: 审批定义编码（开放平台创建审批定义获得）
        user_id: 发起人 open_id（售后场景用用户的 open_id）
        reason: 审批事由（用户消息）
        amount: 涉及金额（文本）
        order_id: 关联订单号

    Raises:
        ApprovalError: 参数缺失 / API 调用失败
    """
    s = get_settings()
    if not approval_code:
        raise ApprovalError("FEISHU_APPROVAL_CODE 未配置，无法发起飞书审批")
    if not user_id:
        raise ApprovalError("user_id(open_id) 为空，无法发起审批")

    # form 必须是 JSON 数组字符串：每元素含 id/type/value（飞书创建实例接口格式，
    # 控件 id/type 需与审批定义表单一致：reason=textarea / amount=number / order_id=input）
    form_items = [
        {"id": "reason", "type": "textarea", "value": reason or ""},
        {"id": "amount", "type": "number", "value": str(amount or "")},
        {"id": "order_id", "type": "input", "value": str(order_id or "")},
    ]

    body: dict[str, Any] = {
        "approval_code": approval_code,
        "open_id": user_id,
        "form": json.dumps(form_items, ensure_ascii=False),
    }
    # 审批人（审批定义节点为「发起人自选」时指定；key 为审批节点 ID）
    if s.FEISHU_APPROVER_OPEN_ID:
        body["node_approver_open_id_list"] = [
            {"key": "APPROVER_1", "value": [s.FEISHU_APPROVER_OPEN_ID]}
        ]

    token = await get_tenant_token()
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                _APPROVAL_CREATE_URL,
                headers={"Authorization": f"Bearer {token}"},
                json=body,
            )
        data = resp.json()
    except Exception as e:
        logger.error("创建审批实例网络异常: %s", e, exc_info=True)
        raise ApprovalError(f"创建审批实例失败: {e}") from e

    if data.get("code") != 0 or resp.status_code >= 400:
        logger.error(
            "创建审批实例失败: code=%s msg=%s", data.get("code"), data.get("msg")
        )
        raise ApprovalError(f"创建审批实例失败: {data.get('msg')}")

    instance_code = (data.get("data") or {}).get("instance_code", "")
    if not instance_code:
        raise ApprovalError("创建审批实例响应缺少 instance_code")
    logger.info("审批实例已创建 approval_code=%s instance_code=%s", approval_code, instance_code)
    return instance_code


def _format_approval_message(req: Any, approved: bool, status: str) -> str:
    """构造审批结果推送消息（售后群）"""
    ctx = req.context or {}
    lines = [
        "【售后工单审批通知】",
        f"审批编号：{req.id}",
        f"订单号：{ctx.get('order_id') or '-'}",
        f"事由：{ctx.get('reason') or '-'}",
        f"审批结果：{'通过 ✅' if approved else '拒绝 ❌'}",
    ]
    return "\n".join(lines)


def _format_user_reply(req: Any, approved: bool, instance_code: str) -> str:
    """构造给用户的自然语言回复（推回原对话窗口）"""
    ctx = req.context or {}
    order_id = ctx.get("order_id") or ""
    if approved:
        return (
            f"您好，订单 {order_id} 的售后申请已审批通过 ✅\n"
            f"审批编号：{instance_code}\n"
            f"退款将按流程处理，请留意账户变动。如有疑问可随时联系。"
        )
    return (
        f"您好，订单 {order_id} 的售后申请审批未通过 ❌\n"
        f"审批编号：{instance_code}\n"
        f"如需了解更多详情或重新申请，请提供订单号联系客服。"
    )


async def _push_approval_to_user(req: Any, reply: str) -> None:
    """把审批结果主动推回原对话窗口（按 dialog_channel）"""
    ctx = req.context or {}
    dialog_channel = ctx.get("dialog_channel") or {"channel": "http"}
    session_id = ctx.get("session_id") or req.thread_id or ""
    channel = dialog_channel.get("channel", "http")

    if channel in ("feishu_p2p", "feishu_group"):
        receive_id = dialog_channel.get("open_id") or dialog_channel.get("chat_id", "")
        if not receive_id:
            logger.warning("approval_push missing receive_id channel=%s", channel)
            return
        from feishu_sdk.dialog import _send_text as send_text
        receive_id_type = "open_id" if channel == "feishu_p2p" else "chat_id"
        try:
            await send_text(receive_id, reply, receive_id_type=receive_id_type)
            logger.info("approval_pushed_to_user channel=%s id=%s", channel, receive_id)
        except Exception as e:
            logger.error("approval_push_to_user failed: %s", e, exc_info=True)
    else:
        # HTTP 通道：写 session.metadata（下次对话回查）
        from gateway.session_mgr import session_mgr
        if not session_id:
            return
        state = session_mgr.get_session(session_id)
        if state is None:
            return
        metadata = state.get("metadata") or {}
        metadata["approval_result_reply"] = reply
        state["metadata"] = metadata
        session_mgr.update_session(session_id, state)
        logger.info("approval_reply_stored sid=%s", session_id)


async def resolve_approval(
    instance_code: str,
    status: str = "",
    operator_id: str = "",
) -> None:
    """审批事件回流：instance_code → intervention → resume + 写 session + 推售后群

    由长连接子线程投递到主事件循环执行（跨线程不能直接 await）。
    """
    from core.human_in_loop import default_hil
    from gateway.n8n_callback_api import push_feishu
    from gateway.session_mgr import session_mgr

    if not instance_code:
        logger.warning("审批事件缺少 instance_code，跳过")
        return

    req = default_hil.find_by_context("feishu_instance_code", instance_code)
    if req is None:
        logger.warning("审批事件未匹配到 intervention: instance_code=%s", instance_code)
        return

    # 非终止状态（如创建时的 PENDING）不改变结果，避免误判拒绝
    if status.upper() in _NON_TERMINAL_STATES:
        logger.info("审批事件非终止态(%s)，跳过干预结果更新", status)
        return

    approved = status.upper() in _APPROVED_STATES
    default_hil.resume(req.id, approved=approved, comment=f"飞书审批:{status}")
    logger.info(
        "approval_resolved instance=%s status=%s intervention=%s",
        instance_code, status, req.id,
    )

    # 审批结果写入 session（供用户回查）
    state = session_mgr.get_session(req.thread_id)
    if state is not None:
        metadata = state.get("metadata") or {}
        metadata["approval_result"] = {
            "intervention_id": req.id,
            "workflow_id": "feishu-approval",
            "status": "approved" if approved else "rejected",
            "result": {"instance_code": instance_code, "status": status},
        }
        # 清除 pending_approval（允许后续重新发起）
        metadata.pop("pending_approval", None)
        state["metadata"] = metadata
        session_mgr.update_session(req.thread_id, state)
        logger.info("approval_result_stored sid=%s", req.thread_id)
    else:
        logger.warning("approval session not found sid=%s", req.thread_id)

    # 主动把审批结果推回原对话窗口（飞书私聊/群聊发消息，HTTP 存 metadata 回查）
    try:
        user_reply = _format_user_reply(req, approved, instance_code)
        await _push_approval_to_user(req, user_reply)
    except Exception as e:
        logger.error("approval_push_failed: %s", e, exc_info=True)

    # 推送到售后群
    try:
        await push_feishu(_format_approval_message(req, approved, status))
    except Exception as e:
        logger.error("审批结果推送售后群失败: %s", e, exc_info=True)


# ---------------------------------------------------------------------------
# 主动查询审批状态（兜底方案：事件订阅不可靠时轮询飞书 API）
# ---------------------------------------------------------------------------

# 轮询间隔（秒）——审批发起后后台任务定时查
_POLL_INTERVAL = 5.0
# 轮询超时（秒）——超过则停止轮询，避免无限后台任务
_POLL_TIMEOUT = 600.0


async def get_instance_status(instance_code: str) -> Optional[str]:
    """调飞书 API 查审批实例当前状态，返回 status（PENDING/APPROVED/REJECTED/...）

    GET /open-apis/approval/v4/instances/{instance_code}
    """
    if not instance_code:
        return None
    token = await get_tenant_token()
    url = _APPROVAL_GET_URL.format(instance_code=instance_code)
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                url, headers={"Authorization": f"Bearer {token}"}
            )
        data = resp.json()
    except Exception as e:
        logger.error("查询审批实例失败 instance=%s: %s", instance_code, e)
        return None
    if data.get("code") != 0:
        logger.warning("查询审批实例失败 code=%s msg=%s", data.get("code"), data.get("msg"))
        return None
    return (data.get("data") or {}).get("status")


async def poll_approval_status(instance_code: str) -> None:
    """后台轮询审批实例状态，终止态时走 resolve_approval

    售后/风控 Agent 发起审批后用 asyncio.create_task 启动本函数，
    不依赖飞书事件订阅（事件推送不可靠，改为主动查 API）。
    状态从 PENDING 变 APPROVED/REJECTED 等 → resolve_approval 同套回流。
    """
    import asyncio

    start = asyncio.get_event_loop().time()
    last_status = None
    logger.info("approval_poll_started instance=%s", instance_code)

    while True:
        try:
            status = await get_instance_status(instance_code)
        except Exception as e:
            logger.warning("approval_poll_error instance=%s: %s", instance_code, e)
            status = None

        if status and status != last_status:
            logger.info("approval_poll_status instance=%s %s->%s", instance_code, last_status, status)
            last_status = status
            # 非终止态跳过（PENDING/APPROVING 等）
            if status.upper() not in _NON_TERMINAL_STATES:
                # 终止态 → 走回流
                await resolve_approval(instance_code, status)
                logger.info("approval_poll_done instance=%s status=%s", instance_code, status)
                return

        # 超时停止
        if asyncio.get_event_loop().time() - start > _POLL_TIMEOUT:
            logger.warning("approval_poll_timeout instance=%s（%ss 无终止态）", instance_code, _POLL_TIMEOUT)
            return

        await asyncio.sleep(_POLL_INTERVAL)

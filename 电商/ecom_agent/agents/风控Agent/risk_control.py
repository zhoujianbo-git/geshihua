"""风控 Agent：大额订单拦截与高危标记

查询订单金额，超过阈值则触发风控标记 + 人工介入。
"""

from __future__ import annotations

from typing import Any, Optional

from agents.base_agent import BaseAgent, extract_order_id
from config.log_config import get_logger
from core.exceptions import MCPToolError, ToolError
from core.human_in_loop import HumanInLoop, default_hil
from core.state_schema import EcomState

logger = get_logger("agent.risk_control")


# 大额订单阈值（元）
LARGE_ORDER_THRESHOLD = 1000.0


class RiskControlAgent(BaseAgent):
    """风控 Agent

    流程：
        1. 提取订单号
        2. 通过 MCP 调 order.get_order
        3. 金额 >= 阈值 → risk_flag=True + 人工介入
        4. 金额 < 阈值 → 标记无风险
    """

    name = "risk_control"

    def __init__(
        self,
        llm=None,
        mcp=None,
        hil: Optional[HumanInLoop] = None,
        threshold: float = LARGE_ORDER_THRESHOLD,
    ):
        super().__init__(llm, mcp)
        self.hil = hil or default_hil
        self.threshold = threshold

    @property
    def system_prompt(self) -> str:
        return (
            "你是电商风控助手。负责大额订单风险提示与人工复核触发。\n"
            "要求：\n"
            "1. 客观陈述订单金额与风险等级\n"
            "2. 不要吓唬用户，仅提示需人工复核\n"
            "3. 不要透露具体风控规则阈值"
        )

    async def run(self, state: EcomState) -> dict[str, Any]:
        user_msg = self._last_user_message(state)
        order_id = extract_order_id(user_msg)

        if not order_id:
            return self._assistant_msg(
                "请提供订单号（格式如 ORD20240001），我来为您进行风控检查。"
            )

        try:
            order = await self._call_tool("order.get_order", {"order_id": order_id})
        except (ToolError, MCPToolError):
            return self._assistant_msg(f"未找到订单 {order_id}，无法进行风控检查。")

        amount = float(order.get("amount", 0))
        update: dict[str, Any] = {"order_info": order}
        metadata = state.get("metadata") or {}

        # 防重复审批：该订单已有 pending 风控审批且未出结果，不再新建
        pending_approval = metadata.get("pending_approval")
        if pending_approval and pending_approval.get("order_id") == order_id and not metadata.get("approval_result"):
            instance = pending_approval.get("instance_code", "")
            return self._assistant_msg(
                f"订单 {order_id} 的风控审批已在进行中（审批编号 {instance}），\n"
                f"请勿重复发起，审批完成后会通知您结果。"
            )

        if amount >= self.threshold:
            session_id = state.get("session_id", "")
            req = self.hil.pause(
                session_id,
                f"大额订单风控审核: {order_id} 金额 {amount} 元",
                context={
                    "order_id": order_id,
                    "amount": amount,
                    "user_id": state.get("user_id", ""),
                },
            )
            update["risk_flag"] = True
            update["handoff_to_human"] = True
            update["handoff_reason"] = f"大额订单: {amount} 元，需人工复核"

            # 业务闭环：风控复用飞书审批（发起审批 → 事件回流 resolve_approval
            # 按 instance_code 反查唤醒，与售后同一套回流机制）
            try:
                from config.settings import get_settings as _get_settings
                from feishu_sdk.approval import create_approval_instance

                approval_code = _get_settings().FEISHU_APPROVAL_CODE
                if not approval_code:
                    raise RuntimeError("FEISHU_APPROVAL_CODE 未配置")

                instance_code = await create_approval_instance(
                    approval_code=approval_code,
                    user_id=state.get("user_id", ""),
                    reason=f"大额订单风控复核: {order_id}",
                    amount=str(amount),
                    order_id=order_id,
                )
                req.context["feishu_instance_code"] = instance_code
                # 启动后台轮询审批状态（兜底：事件订阅不可靠，主动查 API）
                import asyncio
                from feishu_sdk.approval import poll_approval_status
                asyncio.create_task(poll_approval_status(instance_code))
                # 记录 pending_approval 供防重复判断
                update["metadata"] = {
                    **metadata,
                    "pending_approval": {
                        "order_id": order_id,
                        "instance_code": instance_code,
                        "intervention_id": req.id,
                    },
                }
                update["n8n_callback_token"] = req.id
                reply = (
                    f"订单 {order_id} 已触发风控审核。\n"
                    f"金额：{amount} 元\n"
                    f"风险等级：高\n"
                    f"已发起审批，审批完成后会通知您结果。"
                )
            except Exception as e:
                logger.warning(f"风控审批发起失败，降级人工处理: {type(e).__name__}: {e}")
                reply = (
                    f"订单 {order_id} 已触发风控审核。\n"
                    f"金额：{amount} 元\n"
                    f"风险等级：高\n"
                    f"审批系统暂不可用，请等待客服人工复核联系。"
                )
        else:
            update["risk_flag"] = False
            reply = (
                f"订单 {order_id} 风控检查通过。\n"
                f"金额：{amount} 元\n"
                f"风险等级：低"
            )

        update["messages"] = [{"role": "assistant", "content": reply}]
        return update

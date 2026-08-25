"""售后 Agent：售后工单创建

从用户消息提取订单号 → 通过 MCP 调 order.get_order → 通过 MCP 调 n8n.trigger_workflow → 返回结果。
"""

from __future__ import annotations

from typing import Any, Optional

from agents.base_agent import BaseAgent, extract_order_id, _extract_contexts
from config.log_config import get_logger
from core.exceptions import ApprovalError, MCPToolError, N8nError, ToolError
from core.human_in_loop import HumanInLoop, default_hil
from core.state_schema import EcomState

logger = get_logger("agent.aftersale")


# 保留兼容常量（旧 n8n 工作流标识，已废弃但仍被引用/测试）
AFTERSALE_WORKFLOW_ID = "aftersale-ticket"


class AftersaleAgent(BaseAgent):
    """售后 Agent

    流程：
        1. 提取订单号
        2. 无订单号 → 先查 RAG 退换货政策，有结果则回答，否则提示提供订单号
        3. 有订单号 → 通过 MCP 调 order.get_order
        4. 通过 MCP 调 n8n.trigger_workflow 触发售后工单
        5. 返回工单创建结果

    若 N8n 不可用，仍返回友好提示，不阻塞对话。
    """

    name = "aftersale"

    def __init__(self, llm=None, mcp=None, hil: Optional[HumanInLoop] = None):
        super().__init__(llm, mcp)
        self.hil = hil or default_hil

    @property
    def system_prompt(self) -> str:
        return (
            "你是电商售后助手。帮助用户解答退换货政策、创建售后工单。\n"
            "要求：\n"
            "1. 态度友好、共情用户问题\n"
            "2. 政策类问题基于知识库内容回答，不编造\n"
            "3. 工单创建后告知用户预计处理时间\n"
            "4. 不要承诺具体赔偿金额，需人工审核"
        )

    async def run(self, state: EcomState) -> dict[str, Any]:
        user_msg = self._last_user_message(state)
        # 订单号：优先 LLM 提取（metadata.intent_extract），正则兜底
        extract = (state.get("metadata") or {}).get("intent_extract") or {}
        order_id = extract.get("order_id") or extract_order_id(user_msg)

        # 防重复审批：若该订单已有 pending 审批（未出结果），不再新建
        metadata = state.get("metadata") or {}
        pending_approval = metadata.get("pending_approval")
        if pending_approval and pending_approval.get("order_id") == order_id and not metadata.get("approval_result"):
            instance = pending_approval.get("instance_code", "")
            return self._assistant_msg(
                f"订单 {order_id} 的售后审批已在进行中（审批编号 {instance}），\n"
                f"请勿重复发起，审批完成后会通知您结果。"
            )

        if not order_id:
            # 无订单号 → 先查 RAG 退换货政策
            return await self._handle_policy_query(state)

        try:
            order = await self._call_tool("order.get_order", {"order_id": order_id})
        except (ToolError, MCPToolError):
            return self._assistant_msg(f"未找到订单 {order_id}，请确认订单号后重试。")

        session_id = state.get("session_id", "")
        # 对话通道（审批结果主动推回原窗口用，与 sync_agent 同套机制）
        dialog_channel = metadata.get("dialog_channel") or {"channel": "http"}
        update: dict[str, Any] = {"order_info": order}

        try:
            # 创建人工介入请求（等待飞书审批事件回流唤醒）
            intervention = self.hil.pause(
                session_id,
                f"售后退款审核: 订单 {order_id}",
                context={
                    "order_id": order_id,
                    "reason": user_msg,
                    "amount": order.get("amount"),
                    "order_status": order.get("status"),
                    "dialog_channel": dialog_channel,
                    "session_id": session_id,
                },
            )

            # 方案 B：后端直连飞书审批 API 发起审批（替代 n8n aftersale-ticket 工作流）
            from config.settings import get_settings as _get_settings
            from feishu_sdk.approval import create_approval_instance

            approval_code = _get_settings().FEISHU_APPROVAL_CODE
            if not approval_code:
                raise ApprovalError("FEISHU_APPROVAL_CODE 未配置")

            instance_code = await create_approval_instance(
                approval_code=approval_code,
                user_id=state.get("user_id", ""),
                reason=user_msg,
                amount=str(order.get("amount") or ""),
                order_id=order_id,
            )

            # 把 instance_code 关联到 intervention（审批事件回流时反查）
            req = self.hil.get(intervention.id)
            if req is not None:
                req.context["feishu_instance_code"] = instance_code

            # 启动后台轮询审批状态（兜底：事件订阅不可靠，主动查 API）
            import asyncio
            from feishu_sdk.approval import poll_approval_status
            asyncio.create_task(poll_approval_status(instance_code))

            # 记录 pending_approval 供防重复判断（approval_result 回查时清除）
            update["metadata"] = {
                **metadata,
                "pending_approval": {
                    "order_id": order_id,
                    "instance_code": instance_code,
                    "intervention_id": intervention.id,
                },
            }
            update["aftersale_ticket"] = {
                "status": "pending_approval",
                "instance_code": instance_code,
            }
            update["handoff_to_human"] = True
            update["handoff_reason"] = f"售后审批: {intervention.id}"
            reply = (
                f"已为您发起售后审批，请稍候。\n"
                f"订单号：{order_id}\n"
                f"问题：{user_msg}\n"
                f"审批编号：{instance_code}\n"
                f"审批完成后会自动通知，请稍后再次查询审批结果。"
            )
        except Exception as e:
            logger.warning(f"售后审批发起失败，降级手动处理: {type(e).__name__}: {e}")
            update["aftersale_ticket"] = {
                "order_id": order_id,
                "reason": user_msg,
                "status": "pending_manual",
            }
            reply = (
                f"已记录您的售后请求（订单 {order_id}）。\n"
                f"审批系统暂不可用，客服将手动处理，请耐心等待。"
            )

        update["messages"] = [{"role": "assistant", "content": reply}]
        return update

    async def _handle_policy_query(self, state: EcomState) -> dict[str, Any]:
        """无订单号时先查 RAG 退换货政策

        - RAG 有结果 → 用统一 prompt 模板拼知识库片段，基于资料回答政策问题
        - RAG 不可用/失败/无结果 → 直接提示用户提供订单号，不调 LLM 兜底
          （避免 LLM 在没知识库时编造政策条款）

        设计：与 service 的策略不同——售后场景对准确性要求高，
        没有知识库支撑时宁可让用户提供订单号走工单流程，也不要 LLM 幻觉。
        """
        user_msg = self._last_user_message(state)
        context: Optional[str] = None
        if self.mcp is not None:
            try:
                result = await self._call_tool("rag.search_docs", {"query": user_msg})
                # 兼容 MCP _normalize_result 的三种返回格式：
                # - list: json.loads 解析成功
                # - dict: FastMCP structuredContent {"result": "<json str>"}
                # - str: 纯文本/解析失败
                contexts = _extract_contexts(result)
                if contexts:
                    from tools.rag.prompt_template import build_rag_prompt

                    context = build_rag_prompt(user_msg, contexts)
            except Exception as e:
                # RAG 不可用：直接走"提示用户提供订单号"兜底，不调 LLM
                logger.warning(f"RAG 调用失败，走降级路径: {type(e).__name__}: {e}")

        if context is None:
            # RAG 不可用或无结果：不调 LLM，直接引导用户提供订单号
            reply = (
                f"关于您咨询的『{user_msg}』，我需要先查询您的订单信息。\n"
                "请提供订单号（格式：ORD 开头），我帮您创建售后工单。"
            )
            return self._assistant_msg(reply)

        reply = await self._chat(state, extra_context=context)
        return self._assistant_msg(reply)

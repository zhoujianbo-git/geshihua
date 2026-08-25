"""订单查询 Agent：查询订单状态与物流

从用户消息提取订单号 → 通过 MCP 调度中心调用 order.get_order → LLM 组织回复。
"""

from __future__ import annotations

import json
from typing import Any

from agents.base_agent import BaseAgent, extract_order_id
from core.exceptions import MCPToolError, ToolError
from core.state_schema import EcomState


class OrderQueryAgent(BaseAgent):
    """订单查询 Agent

    流程：
        1. 从用户消息提取订单号
        2. 通过 MCP 调度中心调用 order.get_order
        3. 将订单数据作为上下文，让 LLM 组织自然语言回复
    """

    name = "order_query"

    def __init__(self, llm=None, mcp=None):
        super().__init__(llm, mcp)

    @property
    def system_prompt(self) -> str:
        return (
            "你是电商订单查询助手。基于查询到的订单数据，"
            "用自然语言回答用户问题。\n"
            "要求：\n"
            "1. 回复简洁，包含订单号、状态、金额、物流单号（如有）\n"
            "2. 物流单号未发货时显示「未发货」\n"
            "3. 不要编造数据，只基于提供的订单信息"
        )

    async def run(self, state: EcomState) -> dict[str, Any]:
        user_msg = self._last_user_message(state)
        # 订单号：优先 LLM 提取（metadata.intent_extract），正则兜底
        extract = (state.get("metadata") or {}).get("intent_extract") or {}
        order_id = extract.get("order_id") or extract_order_id(user_msg)

        if not order_id:
            return self._assistant_msg(
                "请提供您的订单号（格式如 ORD20240001），我来帮您查询。"
            )

        try:
            order = await self._call_tool("order.get_order", {"order_id": order_id})
        except (ToolError, MCPToolError):
            return self._assistant_msg(f"抱歉，未找到订单 {order_id}。请确认订单号是否正确。")

        update: dict[str, Any] = {"order_info": order}
        context = (
            "查询到的订单数据如下（JSON）：\n"
            + json.dumps(order, ensure_ascii=False, indent=2)
        )
        reply = await self._chat(state, extra_context=context)
        update["messages"] = [{"role": "assistant", "content": reply}]
        return update

"""客服 Agent：商品咨询与推荐

根据用户消息判断是否需要查询商品/库存，通过 MCP 调度中心调用 goods 工具，
再让 LLM 基于真实数据组织回复。
"""

from __future__ import annotations

import json
import re
from typing import Any, Optional

from agents.base_agent import BaseAgent, _extract_contexts
from core.exceptions import MCPToolError, ToolError
from core.state_schema import EcomState

# SKU 正则：SKU + 字母数字（确定性解析兜底，LLM 提取为主）
_SKU_PATTERN = re.compile(r"SKU[-]?[A-Z0-9]+", re.IGNORECASE)

# 库存类关键词（仅作 SKU 分支的辅助判断；寒暄/业务语义判断主体在 LLM）
_STOCK_KEYWORDS = ("库存", "有没有货", "现货", "还有货", "多少件", "有货吗")


def _extract_sku(text: str) -> Optional[str]:
    """从用户消息中提取 SKU 编号"""
    if not text:
        return None
    m = _SKU_PATTERN.search(text)
    return m.group(0).upper() if m else None


class ServiceAgent(BaseAgent):
    """客服 Agent

    处理商品咨询、推荐、库存查询、FAQ 问答、闲聊。
    含 SKU + 库存关键词 → 调 goods.check_stock；
    含 SKU → 调 goods.get_goods；
    其他 → 先查 RAG 知识库，有结果则基于知识库回答，否则纯 LLM 对话。
    """

    name = "service"

    @property
    def system_prompt(self) -> str:
        return (
            "你是电商客服助手「小E」，友好、专业、简洁。\n"
            "职责：\n"
            "1. 解答商品咨询（数码、配件等品类）\n"
            "2. 根据查询到的商品/库存数据，用自然语言回答\n"
            "3. 解答 FAQ（注册、支付、配送、退换货政策等）\n"
            "4. 基于参考资料回答用户问题（资料可能包含商品信息、政策、成绩单等）\n"
            "5. 引导用户下单或查询订单\n"
            "风格：回复不超过 3 句话，必要时用列表。\n"
            "不要编造数据，只基于提供的参考资料回答。"
        )

    async def run(self, state: EcomState) -> dict[str, Any]:
        user_msg = self._last_user_message(state)

        # LLM 已判定的纯寒暄 → 直接 LLM 对话，不查 RAG（避免"你好"被知识库兜底）
        extract = (state.get("metadata") or {}).get("intent_extract") or {}
        if extract.get("is_small_talk"):
            return await self._handle_small_talk(state)

        # SKU：优先用 LLM 提取结果，正则兜底
        sku = extract.get("sku") or _extract_sku(user_msg)

        # 含 SKU + 库存关键词 → 查库存
        if sku and any(k in user_msg for k in _STOCK_KEYWORDS):
            return await self._handle_stock(state, sku)

        # 含 SKU → 查商品详情
        if sku:
            return await self._handle_goods(state, sku)

        # 其他 → 先查 RAG 知识库，无结果再纯 LLM 对话
        return await self._handle_knowledge(state)

    async def _handle_small_talk(self, state: EcomState) -> dict[str, Any]:
        """纯寒暄/闲聊：直接 LLM 对话（不查 RAG，保持自然）"""
        reply = await self._chat(state)
        return self._assistant_msg(reply)

    async def _handle_knowledge(self, state: EcomState) -> dict[str, Any]:
        """先查 RAG 知识库，有结果则用统一 prompt 模板拼接后回答，否则纯 LLM 对话

        RAG 不可用/失败/无结果时优雅降级到纯 LLM，保证主流程不阻塞。
        """
        user_msg = self._last_user_message(state)
        context: Optional[str] = None
        if self.mcp is not None:
            try:
                result = await self._call_tool("rag.search_docs", {"query": user_msg})
                # 兼容 MCP _normalize_result 的三种返回格式（list/dict/str）
                contexts = _extract_contexts(result)
                if contexts:
                    from tools.rag.prompt_template import build_rag_prompt

                    # 宽松模式：检索结果与问题无关时允许常识回答（售后场景保持严格）
                    context = build_rag_prompt(user_msg, contexts, strict=False)
            except Exception:
                # RAG 失败不影响主流程，降级纯 LLM
                pass
        reply = await self._chat(state, extra_context=context)
        if not reply or not reply.strip():
            reply = "抱歉，我暂时无法回答这个问题，请尝试换个方式提问。"
        return self._assistant_msg(reply)

    async def _handle_stock(self, state: EcomState, sku: str) -> dict[str, Any]:
        """查询库存并组织回复"""
        try:
            stock = await self._call_tool("goods.check_stock", {"sku": sku})
        except (ToolError, MCPToolError):
            return self._assistant_msg(f"未找到商品 {sku}，请确认 SKU 编号是否正确。")

        # 同时查商品详情，让回复更丰富
        goods_info: Optional[dict] = None
        try:
            goods_info = await self._call_tool("goods.get_goods", {"sku": sku})
        except (ToolError, MCPToolError):
            pass

        name = goods_info.get("name", sku) if goods_info else sku
        context = f"商品：{name}（SKU: {sku}）\n当前库存：{stock} 件"
        reply = await self._chat(state, extra_context=context)
        return self._assistant_msg(reply)

    async def _handle_goods(self, state: EcomState, sku: str) -> dict[str, Any]:
        """查询商品详情并组织回复"""
        try:
            goods = await self._call_tool("goods.get_goods", {"sku": sku})
        except (ToolError, MCPToolError):
            return self._assistant_msg(f"未找到商品 {sku}，请确认 SKU 编号是否正确。")

        context = (
            "查询到的商品数据如下（JSON）：\n"
            + json.dumps(goods, ensure_ascii=False, indent=2)
        )
        reply = await self._chat(state, extra_context=context)
        return self._assistant_msg(reply)

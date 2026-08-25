"""Agent 抽象基类

统一封装 LLM 调用、状态读写、消息追加逻辑。
所有业务 Agent 继承此类，只关注自身 system_prompt 与 run 实现。
参考 docs/大纲.md 阶段 3.1。
"""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from typing import Any, Optional

from core.exceptions import MCPError
from core.state_schema import EcomState
from llm_adapter.llm_base import LLMBase
from llm_adapter.llm_factory import create_llm
from llm_adapter.token_counter import trim_messages


def _extract_contexts(result: Any) -> list:
    """从 MCP 工具返回值中提取 RAG contexts 列表

    兼容 _normalize_result 的三种返回格式：
    - list: json.loads 解析成功，直接用
    - dict: FastMCP structuredContent，形如 {"result": "<json str>"} 或 {"result": [...]}
    - str: 纯文本（含"未找到"/"检索异常"等兜底文案，或解析失败的 JSON）

    Returns:
        contexts 列表（空列表表示无可用结果）
    """
    raw: Any = result
    # dict: FastMCP structuredContent → 取 "result" 字段
    if isinstance(raw, dict) and "result" in raw:
        raw = raw["result"]
    # str: 尝试 json.loads
    if isinstance(raw, str):
        if "未找到" in raw or "检索异常" in raw:
            return []
        try:
            raw = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return []
    return raw if isinstance(raw, list) else []


# 订单号正则：ORD + 数字（兼容 mock 数据 ORD20240001 等）
_ORDER_ID_PATTERN = re.compile(r"ORD\d+", re.IGNORECASE)

# langchain BaseMessage.type -> 通用 role
_ROLE_MAP = {"human": "user", "ai": "assistant", "system": "system"}


def _normalize_msg(m: Any) -> dict[str, str]:
    """把消息统一为 dict 格式

    LangGraph 的 add_messages reducer 会把 dict 转为 HumanMessage/AIMessage 等
    pydantic 对象；本工具兼容两种输入。
    """
    if isinstance(m, dict):
        return {"role": m.get("role", ""), "content": m.get("content", "")}
    # langchain BaseMessage 对象
    content = getattr(m, "content", "") or ""
    mtype = getattr(m, "type", "") or ""
    role = _ROLE_MAP.get(mtype, mtype)
    return {"role": role, "content": content}


def extract_order_id(text: str) -> Optional[str]:
    """从用户消息中提取订单号

    匹配 ORD20240001 这类格式，不区分大小写。
    """
    if not text:
        return None
    m = _ORDER_ID_PATTERN.search(text)
    return m.group(0).upper() if m else None


class BaseAgent(ABC):
    """Agent 抽象基类

    子类需实现：
        - name: Agent 名称（与图节点名一致）
        - system_prompt: 系统提示词
        - run(state): 节点函数，返回状态更新 dict

    用法：
        class MyAgent(BaseAgent):
            name = "my"
            system_prompt = "你是..."
            async def run(self, state):
                reply = await self._chat(state)
                return {"messages": [{"role": "assistant", "content": reply}]}
    """

    name: str = "base"

    def __init__(self, llm: Optional[LLMBase] = None, mcp=None):
        # llm 可注入，便于测试；默认从工厂创建
        self.llm = llm or create_llm()
        # mcp 调度中心（可选；需要工具的子类必须传入）
        self.mcp = mcp

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """系统提示词"""
        ...

    @abstractmethod
    async def run(self, state: EcomState) -> dict[str, Any]:
        """节点函数：接收状态，返回部分更新"""
        ...

    # ===== 通用辅助方法 =====

    def _last_user_message(self, state: EcomState) -> str:
        """取最近一条 user 消息内容"""
        for m in reversed(state.get("messages") or []):
            d = _normalize_msg(m)
            if d["role"] == "user":
                return d["content"]
        return ""

    def _history_messages(self, state: EcomState) -> list[dict[str, str]]:
        """取历史对话消息（不含 system）"""
        result = []
        for m in (state.get("messages") or []):
            d = _normalize_msg(m)
            if d["role"] in ("user", "assistant"):
                result.append({"role": d["role"], "content": d["content"]})
        return result

    async def _chat(
        self,
        state: EcomState,
        *,
        extra_context: Optional[str] = None,
        max_tokens_limit: int = 6000,
    ) -> str:
        """通用 LLM 调用：system_prompt + 历史 + 可选上下文

        Args:
            state: 当前会话状态
            extra_context: 额外的系统上下文（如查询到的订单数据）
            max_tokens_limit: 上下文裁剪上限

        Returns:
            LLM 回复文本
        """
        messages: list[dict[str, str]] = [
            {"role": "system", "content": self.system_prompt}
        ]
        if extra_context:
            messages.append({"role": "system", "content": extra_context})
        messages.extend(self._history_messages(state))

        # 防止上下文溢出
        messages = trim_messages(messages, limit=max_tokens_limit)

        return await self.llm.chat(messages)

    def _assistant_msg(self, content: str) -> dict[str, Any]:
        """构造 assistant 消息更新"""
        return {"messages": [{"role": "assistant", "content": content}]}

    async def _call_tool(self, full_name: str, params: dict) -> Any:
        """通过 MCP 调度中心调用工具

        自动传入 agent_name=self.name 用于 ACL 校验。
        子类调工具统一走此方法。

        Raises:
            MCPError: 当 self.mcp 为 None 时
        """
        if self.mcp is None:
            raise MCPError(
                f"Agent {self.name} 未注入 MCP 调度中心，无法调用工具 {full_name}"
            )
        return await self.mcp.call_tool(full_name, params, agent_name=self.name)

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name={self.name}>"

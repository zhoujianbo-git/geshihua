"""Agent 状态定义（LangGraph）。

TicketState：从用户提问到"自动回复或建工单"的完整流转状态。
M3 落地时由 graph.py 编排节点消费/产出这些字段。
"""
from __future__ import annotations

from typing import TypedDict

from app.core.rag.retrieval.retriever import RetrievedChunk


class TicketState(TypedDict, total=False):
    """LangGraph 节点间流转的状态。

    - query: 用户原始问题
    - session_id: 会话 ID（多轮对话用）
    - user_id: 客户 ID
    - retrieved: 混合检索结果（rerank 前）
    - context_chunks: 最终上下文块（rerank 后，给 LLM）
    - answer: 生成答案（自动回复场景）
    - confidence: 置信度（BR-1 分流依据）
    - intent: 意图分类结果 {"category","priority","tags"}
    - ticket_id: 建单后工单 ID（转人工场景）
    - action: 最终动作 "auto_reply" | "create_ticket" | "refuse"
    """

    query: str
    session_id: str | None
    user_id: int | None
    retrieved: list[RetrievedChunk]
    context_chunks: list[RetrievedChunk]
    answer: str
    confidence: float
    intent: dict
    ticket_id: int | None
    action: str

"""可调用工具（模板 tools/ 的落地）：Agent 可调用的能力。

- kb_search: 知识库检索（RAG 问答工具）
- ticket_tool: 工单操作（M3 落地）
"""
from __future__ import annotations

from app.core.rag.retrieval.retriever import RetrievedChunk, hybrid_retrieve


class KbSearchTool:
    """知识库检索工具：给 Agent 的 retrieve 节点用。"""

    def __init__(self, top_k: int = 5) -> None:
        self.top_k = top_k

    def run(self, query: str) -> list[RetrievedChunk]:
        return hybrid_retrieve(query, top_k=self.top_k)


class TicketTool:
    """工单工具（M3 落地：建单/查状态/关闭）。"""

    def create(self, customer_id: int, category: str, priority: int, content: str) -> int:
        raise NotImplementedError("M3 实现：调用 ticket service 建单")

    def get_status(self, ticket_id: int) -> str:
        raise NotImplementedError("M3 实现：查询工单状态")

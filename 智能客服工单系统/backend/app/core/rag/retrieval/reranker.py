"""Rerank 封装：委托统一 LLMClient（utils/llm_client.py）。

对召回结果二次排序（FR-2.2），返回按相关性降序的 Top N。
"""
from __future__ import annotations

from functools import lru_cache

from app.config import get_settings
from app.core.rag.retrieval.retriever import RetrievedChunk
from app.utils.llm_client import LLMClient, get_llm


class Reranker:
    """Rerank 客户端（薄封装，HTTP 走统一 LLMClient）。"""

    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm

    def rerank(
        self,
        query: str,
        chunks: list[RetrievedChunk],
        top_n: int | None = None,
    ) -> list[tuple[RetrievedChunk, float]]:
        """重排序 → [(chunk, score)]（降序）。"""
        if not chunks:
            return []
        documents = [c.content for c in chunks]
        ranked = self._llm.rerank(query, documents, top_n=top_n)
        return [(chunks[idx], score) for idx, score in ranked]


@lru_cache
def get_reranker() -> Reranker:
    s = get_settings()
    if not s.rerank_api_key:
        raise RuntimeError("RERANK_API_KEY 未配置，请检查 .env")
    return Reranker(get_llm())

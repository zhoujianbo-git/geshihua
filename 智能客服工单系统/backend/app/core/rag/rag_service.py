"""RAG 服务：检索 → Rerank → 生成 的完整问答链路。

供 Chat API（/api/chat）与评测共用。单一入口，业务层不直接碰各子模块。
"""
from __future__ import annotations

from dataclasses import dataclass

from app.core.rag.retrieval.generator import AnswerResult, generate_answer, get_llm
from app.core.rag.retrieval.reranker import get_reranker
from app.core.rag.retrieval.retriever import RetrievedChunk, hybrid_retrieve


@dataclass
class RagResponse:
    answer: AnswerResult
    retrieved: list[RetrievedChunk]


def ask(query: str, top_k: int = 6, use_rerank: bool = True) -> RagResponse:
    """完整问答链路。

    Args:
        query: 用户问题
        top_k: 最终上下文块数（6-8 为宜：太窄会漏跨产品信息，
               太宽会稀释上下文。默认 6 兼顾质量与成本）
        use_rerank: 是否启用 rerank（M2 可开关对比）
    """
    # 1. 混合检索（召回 top_k * 2，给 rerank 空间）
    retrieved = hybrid_retrieve(query, top_k=top_k * 2, vector_k=15, bm25_k=15)

    # 2. Rerank 二次排序 → Top k
    if use_rerank and len(retrieved) > 1:
        reranked = get_reranker().rerank(query, retrieved, top_n=top_k)
        chunks = [c for c, _ in reranked]
    else:
        chunks = retrieved[:top_k]

    # 3. 生成答案（带引用 + 置信度）
    answer = generate_answer(query, chunks, llm=get_llm())

    return RagResponse(answer=answer, retrieved=chunks)

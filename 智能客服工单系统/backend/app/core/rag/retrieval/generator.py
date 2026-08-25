"""问答生成：基于检索结果生成带引用的答案。

设计（需求 FR-2.3 引用溯源 / FR-2.6 拒答策略）：
1. System prompt 从 prompts/system.md 加载（独立管理）
2. 上下文 = Top N 块（rerank 后），带编号
3. LLM 输出答案 + 引用列表（结构化提取）
4. 置信度：基于检索得分 + 引用覆盖启发式（BR-1）
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.config import get_settings
from app.core.rag.retrieval.retriever import RetrievedChunk
from app.utils.llm_client import LLMClient, get_llm
from app.utils.prompt_loader import render_prompt


@dataclass
class Citation:
    doc_title: str
    heading_path: str
    chunk_id: str


@dataclass
class AnswerResult:
    content: str
    citations: list[Citation] = field(default_factory=list)
    confidence: float = 0.0
    is_refused: bool = False  # 是否拒答（未找到信息）


def _format_context(chunks: list[RetrievedChunk]) -> str:
    """Top 块 → 带编号的上下文文本。"""
    parts = []
    for i, c in enumerate(chunks, start=1):
        parts.append(f"[{i}] 文档《{c.doc_title}》§{c.heading_path or '正文'}\n{c.content}")
    return "\n\n".join(parts)


def generate_answer(
    query: str,
    chunks: list[RetrievedChunk],
    llm: LLMClient | None = None,
) -> AnswerResult:
    """生成答案 + 提取引用 + 置信度。"""
    if llm is None:
        llm = get_llm()

    if not chunks:
        return AnswerResult(
            content="未找到相关信息，建议转人工处理。",
            confidence=0.0,
            is_refused=True,
        )

    context = _format_context(chunks)
    system = render_prompt("system", context=context)
    raw_answer = llm.chat(system, query, temperature=get_settings().llm_temperature)

    # 拒答检测
    is_refused = (
        not raw_answer
        or "未找到相关信息" in raw_answer
        or "无法回答" in raw_answer
        or "建议转人工" in raw_answer
    )

    citations = _extract_citations(raw_answer, chunks)
    confidence = _estimate_confidence(chunks, citations, is_refused)

    return AnswerResult(
        content=raw_answer,
        citations=citations,
        confidence=round(confidence, 3),
        is_refused=is_refused,
    )


def _extract_citations(answer: str, chunks: list[RetrievedChunk]) -> list[Citation]:
    """从答案中提取引用（[来源: 文档名 §章节]）。"""
    citations: list[Citation] = []
    pattern = r"\[来源:\s*([^§\]]+)(?:§([^\]]+))?\]"
    for m in re.finditer(pattern, answer):
        doc_title = m.group(1).strip()
        heading = (m.group(2) or "").strip()
        for c in chunks:
            if c.doc_title == doc_title:
                citations.append(
                    Citation(doc_title=doc_title, heading_path=heading, chunk_id=c.chunk_id)
                )
                break
    # 去重
    seen: set[str] = set()
    unique = []
    for cit in citations:
        if cit.chunk_id not in seen:
            seen.add(cit.chunk_id)
            unique.append(cit)
    return unique


def _estimate_confidence(
    chunks: list[RetrievedChunk], citations: list[Citation], is_refused: bool
) -> float:
    """置信度估计（M2 启发式）：检索得分 + 引用覆盖。"""
    if is_refused or not chunks:
        return 0.0
    top_score = chunks[0].score
    score_part = min(top_score * 40, 1.0)
    cite_part = min(len(citations) / 3, 1.0) * 0.3
    return min(score_part + cite_part, 0.98)

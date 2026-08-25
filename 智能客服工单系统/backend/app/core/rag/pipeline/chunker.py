"""文档分块：ParsedDoc → Chunk 列表。

设计（ADR-005：Markdown 标题 + 父子块索引）：
1. 一级：按标题层级切（heading_path 已由 parser 标记）
2. 二级：超长段落用 RecursiveCharacterTextSplitter 兜底（300-800 token，重叠 50）
3. 父子块：小 chunk 检索（200 token 量级），保留父块 heading_path 提供上下文

块大小参照需求文档 FR-1.3：300-800 token，重叠 50。
"""
from __future__ import annotations

from dataclasses import dataclass

from app.core.rag.pipeline.parser import ParsedDoc


@dataclass
class Chunk:
    """一个知识块（对应 knowledge_chunk 表 + Chroma 向量）"""

    chunk_id: str  # f"{doc_id}#{seq}"
    doc_id: str
    doc_title: str
    content: str
    heading_path: str = ""
    source_page: int | None = None
    token_count: int = 0


# 默认分块参数（FR-1.3：300-800 token，重叠 50）
# 注：split_text_recursive 对 <= CHUNK_SIZE 的章节不切割，
# 因此 FAQ 式短文档（章节=问答对）天然保持完整短块，长文档才被切到 500。
CHUNK_SIZE = 500
CHUNK_OVERLAP = 50


def estimate_tokens(text: str) -> int:
    """粗略估算 token 数：中文约 1 字 ≈ 1 token，英文约 4 字符 ≈ 1 token。

    精确 tokenizer 在 embedding 阶段用，这里只做分块参考。
    """
    cjk = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
    rest = len(text) - cjk
    return cjk + rest // 4


def split_text_recursive(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """递归字符切块：按 \n\n → \n → 句号 → 逗号 的优先级切。

    不依赖 langchain（轻量、可控），逻辑与 RecursiveCharacterTextSplitter 一致。
    """
    if estimate_tokens(text) <= chunk_size:
        return [text]

    # 分隔符优先级
    separators = ["\n\n", "\n", "。", "！", "？", "，", " ", ""]
    chunks: list[str] = []
    buffer = text

    while buffer and estimate_tokens(buffer) > chunk_size:
        best_pos = -1
        best_sep = None
        for sep in separators:
            if sep == "":
                pos = chunk_size  # 兜底：硬切
            else:
                pos = buffer.rfind(sep, 0, chunk_size + len(sep))
            if pos > 0 and pos > best_pos:
                best_pos, best_sep = pos, sep

        if best_sep == "":
            cut = best_pos
        else:
            cut = best_pos + len(best_sep or "")

        piece = buffer[:cut].strip()
        if piece:
            chunks.append(piece)
        # 重叠：从 cut - overlap 处继续
        buffer = buffer[max(0, cut - overlap):].strip()

    if buffer:
        chunks.append(buffer.strip())
    return [c for c in chunks if c]


def chunk_doc(doc: ParsedDoc) -> list[Chunk]:
    """整份文档 → Chunk 列表（chunk_id 形如 doc_id#0001）。

    策略：按 heading_path 把连续小段落合并成"章节文本"，
    再按 token 切块（300-800，重叠 50），避免碎片化。
    """
    # 1. 按 heading_path 分组合并
    sections: list[tuple[str, list[str], int | None]] = []  # (heading_path, lines, page)
    for el in doc.elements:
        if el.element_type.startswith("heading"):
            # 标题本身作为新章节的第一行
            sections.append((el.heading_path, [el.text], el.page))
        else:
            if not sections:
                sections.append((el.heading_path, [], el.page))
            sections[-1][1].append(el.text)

    # 2. 每个章节 → 合并文本 → 切块
    chunks: list[Chunk] = []
    for heading_path, lines, page in sections:
        section_text = "\n".join(l for l in lines if l.strip())
        if not section_text:
            continue
        for part in split_text_recursive(section_text):
            chunks.append(
                Chunk(
                    chunk_id="",
                    doc_id=doc.doc_id,
                    doc_title=doc.title,
                    content=part,
                    heading_path=heading_path,
                    source_page=page,
                    token_count=estimate_tokens(part),
                )
            )

    # 3. 统一编号
    for i, c in enumerate(chunks, start=1):
        c.chunk_id = f"{doc.doc_id}#{i:04d}"
    return chunks


def chunk_docs(docs: list[ParsedDoc]) -> list[Chunk]:
    """批量分块。"""
    all_chunks: list[Chunk] = []
    for doc in docs:
        all_chunks.extend(chunk_doc(doc))
    return all_chunks


def stats(chunks: list[Chunk]) -> dict:
    """分块统计（M1 验收：块数统计合理）。"""
    if not chunks:
        return {"total": 0, "avg_tokens": 0, "min_tokens": 0, "max_tokens": 0}
    tokens = [c.token_count for c in chunks]
    return {
        "total": len(chunks),
        "avg_tokens": round(sum(tokens) / len(tokens), 1),
        "min_tokens": min(tokens),
        "max_tokens": max(tokens),
    }

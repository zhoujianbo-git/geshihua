"""混合检索：向量检索 + BM25 关键词检索 + RRF 融合。

设计（需求 FR-2.1 / 开发路线图 M2-Day3-4）：
1. 向量召回：Chroma（qwen3-embedding-8b）
2. BM25 召回：MySQL FULLTEXT（ngram）——注意：本模块在 M2 阶段先用
   Chroma 的 where 过滤 + 简单关键词做兜底，MySQL FULLTEXT 在 M2.5 接入
3. RRF 融合：score = Σ 1/(k + rank)，k=60

M2 阶段简化：由于 BM25 需要 MySQL 连接，先实现"向量召回 + RRF 结构"，
BM25 部分用内存关键词召回（chunk 正文 term 匹配）占位，M2.5 换 MySQL FULLTEXT。
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from app.core.rag.pipeline.embedder import get_embedder
from app.core.rag.pipeline.vector_store import get_vector_store

RRF_K = 60  # RRF 融合常数


@dataclass
class RetrievedChunk:
    """检索结果"""

    chunk_id: str
    doc_title: str
    heading_path: str
    content: str
    score: float  # 融合后得分（用于排序展示）
    vector_score: float = 0.0
    bm25_score: float = 0.0


# ---------------------------------------------------------------------------
# BM25 占位实现（M2 用内存关键词；M2.5 换 MySQL FULLTEXT）
# ---------------------------------------------------------------------------


def _bm25_keyword_search(
    query: str, top_k: int = 10, corpus: list[dict] | None = None
) -> list[dict]:
    """简易关键词召回：query 分词后按命中数排序。

    占位实现：从 Chroma 全量拉取（174 块规模没问题），M2.5 换成 MySQL 查询。
    """
    store = get_vector_store()
    if corpus is None:
        resp = store.collection.get(include=["documents", "metadatas"])
        corpus = [
            {
                "id": cid,
                "document": doc,
                "metadata": meta,
            }
            for cid, doc, meta in zip(
                resp.get("ids", []),
                resp.get("documents", []),
                resp.get("metadatas", []),
            )
        ]

    # 简单中文分词：按 2-gram 切 query（ngram 思路）
    query = query.replace(" ", "")
    grams = set()
    if len(query) <= 4:
        grams.add(query)
    for i in range(len(query) - 1):
        grams.add(query[i : i + 2])

    scored = []
    for item in corpus:
        text = item["document"] or ""
        hits = sum(1 for g in grams if g and g in text)
        if hits > 0:
            scored.append({**item, "hits": hits})
    scored.sort(key=lambda x: x["hits"], reverse=True)
    return scored[:top_k]


# ---------------------------------------------------------------------------
# 混合检索
# ---------------------------------------------------------------------------


def hybrid_retrieve(query: str, top_k: int = 5, vector_k: int = 10, bm25_k: int = 10) -> list[RetrievedChunk]:
    """混合检索主入口：向量 + BM25 → RRF 融合 → top_k。

    Args:
        query: 用户问题
        top_k: 最终返回条数
        vector_k: 向量召回条数
        bm25_k: BM25 召回条数
    """
    embedder = get_embedder()
    store = get_vector_store()

    # 1. 向量召回
    query_vec = embedder.embed_query(query)
    vector_hits = store.query(query_vec, top_k=vector_k)

    # 2. BM25 关键词召回
    bm25_hits = _bm25_keyword_search(query, top_k=bm25_k)

    # 3. RRF 融合
    rrf_scores: dict[str, dict] = {}
    for rank, hit in enumerate(vector_hits):
        cid = hit["id"]
        rrf_scores.setdefault(
            cid,
            {"doc": hit["document"], "meta": hit["metadata"], "vec": hit["score"], "bm25": 0.0},
        )["rrf"] = 1.0 / (RRF_K + rank + 1)

    for rank, hit in enumerate(bm25_hits):
        cid = hit["id"]
        entry = rrf_scores.setdefault(
            cid,
            {"doc": hit["document"], "meta": hit["metadata"], "vec": 0.0, "bm25": 0.0},
        )
        entry["rrf"] = entry.get("rrf", 0.0) + 1.0 / (RRF_K + rank + 1)
        entry["bm25"] = hit["hits"]

    # 4. 排序取 top_k
    ranked = sorted(rrf_scores.items(), key=lambda kv: kv[1]["rrf"], reverse=True)
    results = []
    for cid, info in ranked[:top_k]:
        meta = info["meta"] or {}
        results.append(
            RetrievedChunk(
                chunk_id=cid,
                doc_title=meta.get("doc_title", ""),
                heading_path=meta.get("heading_path", ""),
                content=info["doc"],
                score=round(info["rrf"], 6),
                vector_score=round(info["vec"], 4),
                bm25_score=info["bm25"],
            )
        )
    return results


@lru_cache
def _retriever_deps():
    """预热依赖（避免首个请求慢）。"""
    return get_embedder(), get_vector_store()


def retrieve_for_test(query: str, top_k: int = 5) -> list[RetrievedChunk]:
    """评测用入口（等价于 hybrid_retrieve）。"""
    return hybrid_retrieve(query, top_k=top_k)

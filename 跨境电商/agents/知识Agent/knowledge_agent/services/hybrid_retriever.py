"""
混合检索模块
向量语义检索 + BM25 关键词检索 双路召回，RRF 融合排序
"""

import math
from typing import List, Dict
from collections import defaultdict

def bm25_search(query: str, chunks: List[Dict], k1: float = 1.5, b: float = 0.75) -> List[Dict]:
    """
    BM25 关键词检索（轻量实现，无需额外依赖）
    对于精确术语、SKU编号、文件名等场景效果远优于向量检索
    
    Args:
        query:  检索查询
        chunks: 候选 chunk 列表，每个 chunk 需含 chunk_id 和 content 字段
        k1:     词频饱和度参数（默认 1.5）
        b:      文档长度归一化参数（默认 0.75）
    
    Returns:
        按 bm25_score 降序排列的 chunk 列表
    """
    query_terms = query.lower().split()
    N = len(chunks)
    if N == 0:
        return []

    avg_dl = sum(len(c["content"].split()) for c in chunks) / N

    # 计算每个查询词的 IDF（逆文档频率）
    df = defaultdict(int)
    for chunk in chunks:
        text = chunk["content"].lower()
        for term in set(query_terms):
            if term in text:
                df[term] += 1
    
    idf = {}

    for term in query_terms:
        idf[term] = math.log((N - df.get(term, 0) + 0.5) / (df.get(term, 0) + 0.5) + 1)

    # 计算每个 chunk 的 BM25 分数
    scored = []
    for chunk in chunks:
        doc_terms = chunk["content"].lower().split()
        dl = len(doc_terms)
        score = 0.0
        for term in query_terms:
            tf = doc_terms.count(term)
            if tf > 0:
                score += idf[term] * (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * dl / avg_dl))
        scored.append({**chunk, "bm25_score": score})

    scored.sort(key=lambda x: x["bm25_score"], reverse=True)
    return scored

def reciprocal_rank_fusion(
    vector_results: List[Dict],
    bm25_results: List[Dict],
    k: int = 60,
    vector_weight: float = 0.6,
    bm25_weight: float = 0.4,
) -> List[Dict]:
    """
    RRF (Reciprocal Rank Fusion) 融合排序
    将向量检索和 BM25 两路结果按排名倒数加权融合
    
    原理：
      排名越靠前 → 1/(k+rank) 越大 → 融合分越高
      k 是平滑常数，防止 rank=1 时分数过于集中
    
    Args:
        vector_results: 向量检索结果列表（按相似度降序）
        bm25_results:   BM25 检索结果列表（按 bm25_score 降序）
        k:              RRF 平滑常数（默认 60）
        vector_weight:  向量路权重（默认 0.6）
        bm25_weight:    BM25 路权重（默认 0.4）
    
    Returns:
        按 hybrid_score 降序排列的融合结果列表
    """
    scores: Dict[str, Dict] = defaultdict(lambda: {"rrf_score": 0.0, "data": None})

    # 向量检索排名贡献
    for rank, item in enumerate(vector_results, start=1):
        chunk_id = item.get("chunk_id")
        if not chunk_id:
            continue
        scores[chunk_id]["rrf_score"] += vector_weight * (1.0 / (k + rank))
        scores[chunk_id]["data"] = item

    # BM25 检索排名贡献
    for rank, item in enumerate(bm25_results, start=1):
        chunk_id = item.get("chunk_id")
        if not chunk_id:
            continue
        scores[chunk_id]["rrf_score"] += bm25_weight * (1.0 / (k + rank))
        # 如果该 chunk 只出现在 BM25 路，也要保留其数据
        if scores[chunk_id]["data"] is None:
            scores[chunk_id]["data"] = item

    # 按融合分数降序排列
    ranked = sorted(scores.items(), key=lambda x: x[1]["rrf_score"], reverse=True)

    result = []
    for chunk_id, info in ranked:
        item = info["data"]
        item["hybrid_score"] = info["rrf_score"]
        result.append(item)

    return result    
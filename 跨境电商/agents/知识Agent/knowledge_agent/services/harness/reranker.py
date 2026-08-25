"""
语义重排序模块
用 Cross-Encoder 对混合检索的粗排结果做精排，大幅提升相关性
"""

from typing import List, Dict
from sentence_transformers import CrossEncoder


_reranker_model = None


def get_reranker():
    """
    懒加载 Cross-Encoder 模型（只加载一次）
    推荐模型：BAAI/bge-reranker-v2-m3（中文最优，568M）
    """
    global _reranker_model
    if _reranker_model is None:
        _reranker_model = CrossEncoder('BAAI/bge-reranker-v2-m3')
        print("[Reranker] Cross-Encoder 模型加载完成")
    return _reranker_model


def rerank(query: str, candidates: List[Dict], top_k: int = 4, score_threshold: float = 0.0) -> List[Dict]:
    """
    Cross-Encoder 语义重排序

    Args:
        query:           用户原始提问
        candidates:      混合检索返回的候选 chunk 列表（需含 content 字段）
        top_k:           精排后保留的条数（默认 4）
        score_threshold: 最低分数阈值，低于此分数的结果丢弃

    Returns:
        按 rerank_score 降序排列的精排结果列表
    """
    if not candidates:
        return []

    reranker = get_reranker()

    # 构造 (query, passage) 配对
    pairs = [(query, item.get("content", "")) for item in candidates]

    # Cross-Encoder 打分
    scores = reranker.predict(pairs)

    # 将分数附加到每个 chunk
    for item, score in zip(candidates, scores):
        item["rerank_score"] = float(score)

    # 按重排序分数降序排列
    candidates.sort(key=lambda x: x["rerank_score"], reverse=True)

    # 先按阈值过滤，再截断 top_k
    if score_threshold > 0:
        candidates = [c for c in candidates if c["rerank_score"] >= score_threshold]

    return candidates[:top_k]

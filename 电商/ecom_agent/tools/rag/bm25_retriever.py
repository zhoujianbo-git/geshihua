"""BM25 检索器

基于 jieba 分词 + rank_bm25 库实现关键词检索，与向量检索互补。

API 设计：
- 从 DocChunk 列表构建 BM25 索引（id/content/source/chunk_index）
- 检索时 jieba 分词 query → BM25 算分 → 返回 Top-K
- 索引在 RAG server 启动时一次性构建（从 DocLoader 加载所有 chunks）

依赖：rank_bm25, jieba
"""
from __future__ import annotations

import threading
from typing import Optional

from config.log_config import get_logger
from tools.rag.doc_loader import DocChunk

logger = get_logger("rag.bm25_retriever")


class BM25Retriever:
    """BM25 关键词检索器（jieba 分词 + rank_bm25）

    线程安全：构建索引时加锁，查询时只读。
    """

    def __init__(self) -> None:
        self._chunks: list[DocChunk] = []
        self._tokenized: list[list[str]] = []  # 与 chunks 同序，已分词
        self._bm25 = None
        self._lock = threading.Lock()
        self._built = False

    @property
    def is_built(self) -> bool:
        return self._built and self._bm25 is not None

    @property
    def corpus_size(self) -> int:
        return len(self._chunks)

    def build(self, chunks: list[DocChunk]) -> int:
        """构建 BM25 索引

        Args:
            chunks: 文档片段列表（通常从 DocLoader.load_all() 拿到）

        Returns:
            索引中文档数量
        """
        if not chunks:
            logger.warning("BM25 索引构建跳过：chunks 为空")
            with self._lock:
                self._chunks = []
                self._tokenized = []
                self._bm25 = None
                self._built = False
            return 0

        # 延迟 import：避免 jieba 初始化拖慢模块加载
        import jieba
        from rank_bm25 import BM25Okapi

        with self._lock:
            self._chunks = list(chunks)
            # jieba 分词（精确模式）
            self._tokenized = [list(jieba.cut(c.content)) for c in self._chunks]
            self._bm25 = BM25Okapi(self._tokenized)
            self._built = True

        logger.info(f"BM25 索引构建完成，共 {len(self._chunks)} 个片段")
        return len(self._chunks)

    def search(self, query: str, top_k: int = 8) -> list[dict]:
        """检索 Top-K 最相关的文档片段

        Args:
            query: 原始查询文本
            top_k: 返回的最多片段数

        Returns:
            [{"content": str, "source": str, "score": float, "chunk_index": int, "id": str}]
            按 BM25 分数倒序
        """
        if not self.is_built or self._bm25 is None or not self._chunks:
            return []

        import jieba

        query_tokens = list(jieba.cut(query))
        if not query_tokens:
            return []

        scores = self._bm25.get_scores(query_tokens)
        # 按分数倒序取 Top-K
        # scores 是 numpy array 或 list，与 chunks 同序
        indexed = list(enumerate(scores))
        indexed.sort(key=lambda x: x[1], reverse=True)

        results: list[dict] = []
        for idx, score in indexed[:top_k]:
            if score <= 0:
                # BM25 分数为 0 表示无关键词匹配，跳过
                continue
            chunk = self._chunks[idx]
            results.append(
                {
                    "id": chunk.id,
                    "content": chunk.content,
                    "source": chunk.source,
                    "chunk_index": chunk.chunk_index,
                    "score": round(float(score), 4),
                }
            )
        return results


# ------------------------------------------------------------------
# 全局单例（与 embedding_client.py 一致风格）
# ------------------------------------------------------------------

_singleton: Optional[BM25Retriever] = None
_singleton_lock = threading.Lock()


def get_bm25_retriever() -> BM25Retriever:
    """获取全局 BM25 检索器单例

    首次调用时创建空实例；索引需由调用方（如 RAG server 预热）主动构建。
    """
    global _singleton
    if _singleton is None:
        with _singleton_lock:
            if _singleton is None:
                _singleton = BM25Retriever()
    return _singleton


def reset_bm25_retriever() -> None:
    """重置单例（测试用）"""
    global _singleton
    with _singleton_lock:
        _singleton = None

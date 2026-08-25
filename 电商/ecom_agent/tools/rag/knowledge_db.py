"""ChromaDB 向量库封装

embedding 改用硅基流动 API（BAAI/bge-large-zh-v1.5，dim=1024）：
- 入库时先调 embedding_client.embed_texts() 拿向量，再传 embeddings= 给 chromadb
- 查询时同样先调 embed_query() 拿 query 向量，再传 query_embeddings= 给 chromadb
- 不再使用 chromadb 的 embedding_function 参数（避免与本地 BGE 模型耦合）

chroma PersistentClient 仍负责向量存储 + 余弦相似度检索（metadata={"hnsw:space": "cosine"}）。
collection 名带 _sf 后缀（siliconflow），与旧 bge-small 索引隔离。

API 设计：
- add_documents / query 都是 async（因为内部要 await httpx 调硅基流动）
- 提供 async_to_thread 风格的同步包装给同步调用方（启动期构建索引等）
"""
from __future__ import annotations

import asyncio
import threading
from pathlib import Path
from typing import Any, Optional

from config.log_config import get_logger
from config.path_config import STORAGE_KNOWLEDGE_DIR
from tools.rag.doc_loader import DocChunk
from tools.rag.embedding_client import get_embedding_client

logger = get_logger("rag.knowledge_db")

# chromadb 持久化目录
DB_DIR = STORAGE_KNOWLEDGE_DIR.parent / "chromadb"
# 集合名带 _sf 后缀（siliconflow），与旧 bge-small 索引隔离避免维度不匹配
COLLECTION_NAME = "ecom_knowledge_sf"


class KnowledgeDB:
    """ChromaDB 向量库封装（embedding 走硅基流动 API）

    add_documents / query 都是 async 方法，因为内部需要 await 硅基流动 API。
    同步调用方用 _run_sync 包装（启动期构建索引等场景）。
    """

    def __init__(
        self,
        db_dir: Optional[Any] = None,
        collection_name: str = COLLECTION_NAME,
    ) -> None:
        self.db_dir = db_dir or DB_DIR
        self.collection_name = collection_name
        self._client = None
        self._collection = None
        # 保护 _ensure_client 防止后台预热线程与首次查询并发初始化竞态
        self._init_lock = threading.Lock()

    def _ensure_client(self):
        """惰性初始化 chromadb client（首次调用时创建）

        快速路径检查 _collection（而非 _client），确保只有在
        client + collection 都就绪后才跳过锁，避免半初始化竞态。
        """
        if self._collection is not None:
            return
        with self._init_lock:
            if self._collection is not None:
                return
            import time

            t0 = time.time()
            logger.info("_ensure_client: import chromadb...")
            import chromadb

            logger.info(f"_ensure_client: PersistentClient ({time.time()-t0:.1f}s)")
            self.db_dir.mkdir(parents=True, exist_ok=True)
            self._client = chromadb.PersistentClient(path=str(self.db_dir))
            # 不传 embedding_function：所有向量都从外部 API 拿
            logger.info(f"_ensure_client: get_or_create_collection ({time.time()-t0:.1f}s)")
            self._collection = self._client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"},
            )
            logger.info(
                f"ChromaDB 已初始化: {self.db_dir} (耗时 {time.time()-t0:.1f}s)"
            )

    @property
    def count(self) -> int:
        """当前集合中文档数量"""
        if self._collection is None:
            return 0
        try:
            return self._collection.count()
        except Exception:
            return 0

    async def add_documents(self, chunks: list[DocChunk]) -> int:
        """批量入库文档片段，返回入库数量

        异步：先 await 硅基流动 API 拿所有 chunk 的 embedding → 再 upsert 到 chroma
        """
        if not chunks:
            return 0
        # 1. 调硅基流动拿向量（await 即可，已在事件循环里）
        embeddings = await get_embedding_client().embed_texts(
            [c.content for c in chunks]
        )

        # 2. upsert 到 chroma（同步 I/O，但在 async 方法里可直接调用，
        #    chroma 自身是阻塞的——生产环境可进一步用 to_thread 包装）
        self._ensure_client()
        assert self._collection is not None

        ids = [c.id for c in chunks]
        contents = [c.content for c in chunks]
        metadatas = [c.to_metadata() for c in chunks]

        # upsert（存在则更新）
        self._collection.upsert(
            ids=ids, documents=contents, metadatas=metadatas, embeddings=embeddings
        )
        logger.info(f"已入库 {len(chunks)} 个文档片段（硅基流动 embedding）")
        return len(chunks)

    async def query(
        self, query_text: str, top_k: int = 3
    ) -> list[dict]:
        """语义检索，返回 top_k 个最相关片段

        异步：先 await 硅基流动 API 算 query 向量 → 再 query chroma
        返回格式：[{"content": str, "source": str, "score": float}]
        """
        # 1. 先算 query 向量
        qvec = await get_embedding_client().embed_query(query_text)

        # 2. 再查 chroma
        self._ensure_client()
        assert self._collection is not None

        if self._collection.count() == 0:
            logger.warning("知识库为空，无检索结果")
            return []

        results = self._collection.query(
            query_embeddings=[qvec],
            n_results=min(top_k, self._collection.count()),
        )

        # 解析结果
        documents = results.get("documents", [[]])
        metadatas = results.get("metadatas", [[]])
        distances = results.get("distances", [[]])

        if not documents or not documents[0]:
            return []

        items = []
        for i, doc in enumerate(documents[0]):
            meta = metadatas[0][i] if metadatas and len(metadatas[0]) > i else {}
            dist = distances[0][i] if distances and len(distances[0]) > i else 0.0
            # chromadb distance 越小越相似，转成相似度分数
            score = 1.0 - dist
            items.append(
                {
                    "content": doc,
                    "source": meta.get("source", "未知"),
                    "score": round(score, 4),
                }
            )
        return items

    def clear(self) -> None:
        """清空集合"""
        if self._client is None:
            return
        try:
            self._client.delete_collection(name=self.collection_name)
        except Exception:
            pass
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info("知识库集合已清空")

    def count_by_source(self) -> dict[str, int]:
        """按 source（文件名）统计已索引 chunk 数

        供控制台知识库文档列表展示每个文件的已索引片段数。
        """
        try:
            self._ensure_client()
        except Exception:
            return {}
        if self._collection is None:
            return {}
        try:
            result = self._collection.get(include=["metadatas"])
        except Exception:
            return {}
        counts: dict[str, int] = {}
        for meta in result.get("metadatas", []) or []:
            src = meta.get("source", "") if isinstance(meta, dict) else ""
            if src:
                counts[src] = counts.get(src, 0) + 1
        return counts

    def delete_by_source(self, source: str) -> int:
        """删除某 source（文件名）对应的所有向量，返回删除条数"""
        try:
            self._ensure_client()
        except Exception:
            return 0
        if self._collection is None:
            return 0
        try:
            result = self._collection.get(where={"source": source})
        except Exception:
            return 0
        ids = result.get("ids", []) or []
        if ids:
            self._collection.delete(ids=ids)
        logger.info("已删除 source=%s 的 %d 个向量", source, len(ids))
        return len(ids)

    # ----- 同步包装（启动期 / 测试用）-----

    def add_documents_sync(self, chunks: list[DocChunk]) -> int:
        """同步包装：调 add_documents（asyncio.run 启动新事件循环）

        适用：启动期构建索引、测试 fixture、CLI 脚本。
        不能在已有事件循环的线程里调（会冲突）。
        """
        return asyncio.run(self.add_documents(chunks))

    def query_sync(self, query_text: str, top_k: int = 3) -> list[dict]:
        """同步包装：调 query（asyncio.run 启动新事件循环）"""
        return asyncio.run(self.query(query_text, top_k))

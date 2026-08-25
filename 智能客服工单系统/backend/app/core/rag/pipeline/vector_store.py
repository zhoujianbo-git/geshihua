"""向量库封装：Chroma 嵌入式（PersistentClient）。

设计（ADR-001：Chroma 全程）：
- 开发/生产统一 Chroma PersistentClient（零运维，数据落盘）
- Collection: "knowledge_chunks"
- 元数据（metadata）存结构化字段，向量在 Chroma，正文在 MySQL（元数据留 MySQL 引用）
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.config import get_settings

COLLECTION_NAME = "knowledge_chunks"


class VectorStore:
    """Chroma 向量库封装。"""

    def __init__(self, persist_dir: str | Path) -> None:
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(
            path=str(self.persist_dir),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        # get_or_create：幂等，重复调用不报错
        self.collection = self.client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},  # 余弦相似度
        )

    # ------------------------------------------------------------------
    # 写入
    # ------------------------------------------------------------------

    def add_chunks(
        self,
        chunk_ids: list[str],
        embeddings: list[list[float]],
        documents: list[str],
        metadatas: list[dict],
    ) -> None:
        """批量写入（upsert 语义：同 id 覆盖）。"""
        if not chunk_ids:
            return
        self.collection.upsert(
            ids=chunk_ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )

    # ------------------------------------------------------------------
    # 查询
    # ------------------------------------------------------------------

    def query(
        self,
        query_embedding: list[float],
        top_k: int = 10,
        where: dict | None = None,
    ) -> list[dict]:
        """向量检索 → [{id, document, metadata, distance}]（按相似度降序）。

        distance 是余弦距离（0=最相似），转换为 score = 1 - distance。
        """
        resp = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where,
        )
        results = []
        ids = (resp.get("ids") or [[]])[0]
        docs = (resp.get("documents") or [[]])[0]
        metas = (resp.get("metadatas") or [[]])[0]
        dists = (resp.get("distances") or [[]])[0]

        for i, cid in enumerate(ids):
            results.append(
                {
                    "id": cid,
                    "document": docs[i] if i < len(docs) else "",
                    "metadata": metas[i] if i < len(metas) else {},
                    "score": round(1.0 - dists[i], 4) if i < len(dists) else 0.0,
                }
            )
        return results

    def count(self) -> int:
        return self.collection.count()

    def reset(self) -> None:
        """清空集合（重建索引时用）。"""
        self.client.delete_collection(COLLECTION_NAME)
        self.collection = self.client.create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )


@lru_cache
def get_vector_store() -> VectorStore:
    s = get_settings()
    return VectorStore(s.chroma_persist_abs)  # 绝对路径，与 cwd 无关

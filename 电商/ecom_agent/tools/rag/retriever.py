"""检索器

组合 DocLoader + KnowledgeDB + BM25 + Reranker，提供 RAG 7 步流程的步骤 1-4 编排：
1. Query 预处理（口语润色/错别字修正，LLM 驱动）
2. Query 向量化（硅基流动 bge-large-zh-v1.5）
3. 混合检索召回（向量 Top8 + BM25 Top8 → 合并去重）
4. Rerank 重排精筛（硅基流动 BAAI/bge-reranker-v2-m3，取 Top3）

步骤 5-6（Prompt 模板拼接 + LLM 生成）由 agent 侧执行：
  agent 调 rag.search_docs → 拿到精选片段 JSON → 用 prompt_template.build_rag_prompt 拼接 → 送 LLM

- build_index: 加载知识库目录文档 → 入库 + 构建 BM25 索引
- search: 旧版纯向量检索（保留向后兼容）
- search_pipeline: 新版 RAG 7 步流程步骤 1-4 编排
"""
from __future__ import annotations

import json
from typing import Optional

from config.log_config import get_logger
from config.path_config import STORAGE_KNOWLEDGE_DIR
from tools.rag.doc_loader import DocLoader, DocChunk
from tools.rag.knowledge_db import KnowledgeDB

logger = get_logger("rag.retriever")

# RAG 7 步流程参数
VECTOR_TOP_K = 8       # 步骤3：向量检索召回数
BM25_TOP_K = 8         # 步骤3：BM25 检索召回数
RERANK_TOP_N = 3       # 步骤4：rerank 精筛后保留数


class Retriever:
    """知识库检索器

    首次调用 search 时自动构建索引（如果知识库为空且知识库目录有文件）。
    后续调用复用已有索引（chromadb 持久化）。
    """

    def __init__(
        self,
        knowledge_dir: Optional[any] = None,
        db_dir: Optional[any] = None,
    ) -> None:
        self.knowledge_dir = knowledge_dir or STORAGE_KNOWLEDGE_DIR
        self._loader = DocLoader(knowledge_dir=self.knowledge_dir)
        # db_dir 可注入用于测试隔离；None 时用 KnowledgeDB 默认路径
        self._db = KnowledgeDB(db_dir=db_dir)
        self._indexed = False
        # BM25 检索器（懒加载单例）
        self._bm25 = None

    def _get_bm25(self):
        """获取全局 BM25 检索器单例

        用全局单例而非实例级别：RAG server lifespan 预构建的 BM25 索引
        可被所有 Retriever 实例复用，避免每次 search_docs 调用都重建索引。
        """
        from tools.rag.bm25_retriever import get_bm25_retriever

        return get_bm25_retriever()

    def build_index(self, force: bool = False) -> int:
        """加载知识库目录文档并入库 + 构建 BM25 索引（同步版本）

        Args:
            force: True 时先清空旧索引再重建
        Returns:
            入库的文档片段数
        """
        if force:
            self._db.clear()
            self._indexed = False

        chunks = self._loader.load_all()
        if not chunks:
            logger.warning("知识库目录无文档，跳过索引构建")
            return 0

        # 同步包装：内部用 asyncio.run 调硅基流动 API
        count = self._db.add_documents_sync(chunks)
        self._indexed = True
        # 同步构建 BM25 索引
        self._get_bm25().build(chunks)
        logger.info(f"索引构建完成，共 {count} 个片段（向量库 + BM25）")
        return count

    async def build_index_async(self, force: bool = False) -> int:
        """加载知识库目录文档并入库 + 构建 BM25 索引（异步版本）"""
        if force:
            self._db.clear()
            self._indexed = False

        chunks = self._loader.load_all()
        if not chunks:
            logger.warning("知识库目录无文档，跳过索引构建")
            return 0

        count = await self._db.add_documents(chunks)
        self._indexed = True
        # 同步构建 BM25 索引（jieba 分词是 CPU 任务，不阻塞事件循环太久）
        self._get_bm25().build(chunks)
        logger.info(f"索引构建完成，共 {count} 个片段（向量库 + BM25）")
        return count

    def _ensure_index(self) -> None:
        """确保索引已构建（如果知识库为空但目录有文件，自动构建）"""
        if self._indexed or self._db.count > 0:
            self._indexed = True
            # 若 BM25 未构建则补建（向后兼容场景：旧索引已存在但 BM25 未建）
            bm25 = self._get_bm25()
            if not bm25.is_built:
                chunks = self._loader.load_all()
                if chunks:
                    bm25.build(chunks)
            return
        # 知识库为空，尝试构建
        chunks = self._loader.load_all()
        if chunks:
            self._db.add_documents_sync(chunks)
            self._get_bm25().build(chunks)
            self._indexed = True

    def search(self, query: str, top_k: int = 3) -> str:
        """检索知识库，返回格式化结果（同步包装）

        返回 JSON 字符串，格式：
        - 有结果: [{"content":..., "source":..., "score":...}, ...]
        - 无结果: "未找到相关文档"
        """
        try:
            self._ensure_index()
            results = self._db.query_sync(query, top_k=top_k)
            if not results:
                return "未找到相关文档"
            return json.dumps(results, ensure_ascii=False)
        except Exception as e:
            logger.error(f"检索失败: {e}", exc_info=True)
            return f"检索异常: {e}"

    async def search_async(self, query: str, top_k: int = 3) -> str:
        """检索知识库，返回格式化结果（异步版本，旧版纯向量检索）"""
        try:
            # 异步场景下 _ensure_index 也要走异步路径
            if not (self._indexed or self._db.count > 0):
                chunks = self._loader.load_all()
                if chunks:
                    await self._db.add_documents(chunks)
                    self._get_bm25().build(chunks)
                    self._indexed = True
            results = await self._db.query(query, top_k=top_k)
            if not results:
                return "未找到相关文档"
            return json.dumps(results, ensure_ascii=False)
        except Exception as e:
            logger.error(f"检索失败: {e}", exc_info=True)
            return f"检索异常: {e}"

    def search_raw(self, query: str, top_k: int = 3) -> list[dict]:
        """检索知识库，返回原始结果列表（供程序调用，旧版纯向量检索）"""
        self._ensure_index()
        return self._db.query_sync(query, top_k=top_k)

    # ------------------------------------------------------------------
    # RAG 7 步流程：步骤 1-4 编排
    # ------------------------------------------------------------------

    async def search_pipeline(
        self,
        query: str,
        *,
        vector_top_k: int = VECTOR_TOP_K,
        bm25_top_k: int = BM25_TOP_K,
        rerank_top_n: int = RERANK_TOP_N,
    ) -> list[dict]:
        """RAG 7 步流程步骤 1-4 编排

        步骤：
        1. Query 预处理（LLM 润色/纠错，可配置关闭）
        2. Query 向量化（在步骤3向量检索时内部完成）
        3. 混合检索召回：向量 Top-K + BM25 Top-K → 合并去重
        4. Rerank 重排精筛：硅基流动 rerank API，取 Top-N

        Args:
            query: 用户原始 query
            vector_top_k: 向量检索召回数（默认 8）
            bm25_top_k: BM25 检索召回数（默认 8）
            rerank_top_n: rerank 精筛后保留数（默认 3）

        Returns:
            精选片段列表 [{"content": str, "source": str, "score": float, "rerank_score": float, ...}]
            按 rerank 分数倒序；若 rerank 失败则按混合检索分数倒序
            知识库为空或检索失败时返回空列表

        Note:
            - 步骤5-6（Prompt 模板 + LLM 生成）由 agent 侧执行
            - 本方法只做检索编排，返回结构化片段供 agent 拼接
        """
        if not query or not query.strip():
            return []

        # 步骤1：Query 预处理（失败回退原 query）
        try:
            from tools.rag.query_preprocessor import get_query_preprocessor

            processed_query = await get_query_preprocessor().preprocess(query)
        except Exception as e:
            logger.warning(f"Query 预处理异常，使用原 query: {e}")
            processed_query = query

        # 确保索引就绪（向量库 + BM25）
        await self._ensure_index_async()

        # 知识库为空直接返回
        if self._db.count == 0:
            logger.info("知识库为空，search_pipeline 返回空列表")
            return []

        # 步骤3：混合检索
        vector_results: list[dict] = []
        bm25_results: list[dict] = []

        # 向量检索
        try:
            vector_results = await self._db.query(processed_query, top_k=vector_top_k)
        except Exception as e:
            logger.warning(f"向量检索失败: {e}")

        # BM25 检索
        try:
            bm25 = self._get_bm25()
            if bm25.is_built:
                bm25_results = bm25.search(processed_query, top_k=bm25_top_k)
            else:
                logger.warning("BM25 索引未构建，跳过 BM25 检索")
        except Exception as e:
            logger.warning(f"BM25 检索失败: {e}")

        # 合并去重（按 content 去重，保留首次出现的版本，叠加来源标记）
        merged = self._merge_dedupe(vector_results, bm25_results)
        if not merged:
            logger.info(f"混合检索无结果（query={processed_query!r}）")
            return []

        # 步骤4：Rerank 重排精筛
        try:
            from tools.rag.reranker import get_reranker_client

            reranker = get_reranker_client()
            reranked = await reranker.rerank_chunks(
                processed_query, merged, top_n=rerank_top_n
            )
            logger.info(
                f"RAG pipeline 完成: query={processed_query!r}, "
                f"vector={len(vector_results)}, bm25={len(bm25_results)}, "
                f"merged={len(merged)}, rerank_top={len(reranked)}"
            )
            return reranked
        except Exception as e:
            # rerank 失败回退：按混合检索分数倒序取 top_n
            logger.warning(f"Rerank 异常，回退混合检索分数排序: {e}")
            fallback = sorted(
                merged, key=lambda x: x.get("score", 0.0), reverse=True
            )
            return fallback[:rerank_top_n]

    async def _ensure_index_async(self) -> None:
        """异步场景下确保索引就绪（向量库 + BM25）"""
        if self._indexed or self._db.count > 0:
            self._indexed = True
            bm25 = self._get_bm25()
            if not bm25.is_built:
                chunks = self._loader.load_all()
                if chunks:
                    bm25.build(chunks)
            return
        chunks = self._loader.load_all()
        if chunks:
            await self._db.add_documents(chunks)
            self._get_bm25().build(chunks)
            self._indexed = True

    @staticmethod
    def _merge_dedupe(
        vector_results: list[dict], bm25_results: list[dict]
    ) -> list[dict]:
        """合并向量 + BM25 检索结果并按 content 去重

        Args:
            vector_results: 向量检索结果，每项含 content/source/score
            bm25_results: BM25 检索结果，每项含 content/source/score

        Returns:
            去重后的合并列表（保留首次出现版本，附加 source_from 标记）
            排序：向量 score 优先（向量分数归一化到 0-1，BM25 分数跨度大不归一）
        Note:
            - 按 content 完全匹配去重（也可按 chunk id，但 content 更通用）
            - 保留首次出现的版本，附加 source_from=["vector", "bm25"] 之一或两者
        """
        seen: set[str] = set()
        merged: list[dict] = []

        for r in vector_results:
            content = r.get("content", "")
            if not content or content in seen:
                continue
            seen.add(content)
            item = dict(r)
            item["source_from"] = "vector"
            merged.append(item)

        for r in bm25_results:
            content = r.get("content", "")
            if not content or content in seen:
                # 已在向量结果中，标记为 both
                for existing in merged:
                    if existing.get("content") == content:
                        existing["source_from"] = "both"
                        break
                continue
            seen.add(content)
            item = dict(r)
            item["source_from"] = "bm25"
            merged.append(item)

        return merged

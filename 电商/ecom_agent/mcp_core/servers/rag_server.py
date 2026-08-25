"""RAG 工具 MCP server

基于 ChromaDB 向量库的知识库检索，支持 txt/markdown 文档。
embedding 改用硅基流动 API（BAAI/bge-large-zh-v1.5），无需本地 BGE 模型。

知识库文件存放在 storage/knowledge_files/ 目录。

启动：
    python -m mcp_core.servers.rag_server
"""
from __future__ import annotations

import json
import os
import threading
import time
from contextlib import asynccontextmanager
from typing import Any, Optional

from config.log_config import get_logger

logger = get_logger("rag.server")

# 离线模式环境变量：硅基流动是云端 API，联网必须
# 但保留 TRANSFORMERS_OFFLINE 以防本地仍残留 sentence-transformers 触发联网校验
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_HUB_OFFLINE", "1")


# ── 状态标记（仅由 _state_lock 保护读写）──────────────────────────
# lifespan 预热完成后设置 _ready=True
# 业务协程只读取，不等待（lifespan 在 server 接收请求前完成）
_ready: bool = False
_init_error: Optional[str] = None
_state_lock = threading.Lock()


def _is_ready() -> bool:
    """业务协程调用：返回是否就绪"""
    with _state_lock:
        return _ready


def _get_init_error() -> Optional[str]:
    with _state_lock:
        return _init_error


def _set_ready(value: bool) -> None:
    with _state_lock:
        global _ready
        _ready = value


def _set_init_error(value: Optional[str]) -> None:
    with _state_lock:
        global _init_error
        _init_error = value


@asynccontextmanager
async def _lifespan(app):
    """MCP server lifespan：在主事件循环里跑预热

    替代旧的子线程 + asyncio.run() 方案，避免 embedding client 的
    httpx.AsyncClient 绑定到预热线程的临时事件循环（关闭后业务调用
    会报 "Event loop is closed"）。

    预热在 server 接收请求前完成（约 2-3s），所有 httpx client 绑定
    到主事件循环，业务调用复用同一循环，无冲突。
    """
    global _ready, _init_error
    t0 = time.time()
    logger.info("RAG 预热开始（主事件循环 lifespan）")

    try:
        # 1. 硅基流动连通性测试（调一次轻量 embed）
        from tools.rag.embedding_client import get_embedding_client

        try:
            # 在主事件循环里 await，httpx.AsyncClient 绑定到主循环
            await get_embedding_client().embed_query("ping")
            logger.info(f"硅基流动连通正常 ({time.time()-t0:.1f}s)")
        except RuntimeError as e:
            raise RuntimeError(
                f"硅基流动 API 不可用: {e}（请检查 SILICONFLOW_API_KEY）"
            ) from e

        # 2. 预热 chroma 客户端（惰性建集合，确保 metadata 正确）
        from tools.rag.knowledge_db import KnowledgeDB

        db = KnowledgeDB()
        db._ensure_client()
        logger.info(
            f"Chroma 已就绪，集合 {db.collection_name} 当前 {db.count} 条（{time.time()-t0:.1f}s）"
        )

        # 3. 预构建 BM25 索引（jieba 分词约 0.5s，提前做避免首查询延迟）
        try:
            from tools.rag.doc_loader import DocLoader
            from tools.rag.bm25_retriever import get_bm25_retriever

            loader = DocLoader()
            chunks = loader.load_all()
            if chunks:
                get_bm25_retriever().build(chunks)
                logger.info(
                    f"BM25 索引预构建完成，{len(chunks)} 个片段（{time.time()-t0:.1f}s）"
                )
        except Exception as e:
            # BM25 预构建失败不阻塞启动，search_pipeline 会惰性构建
            logger.warning(f"BM25 预构建失败（不影响启动，将惰性构建）: {e}")

        _set_ready(True)
        logger.info(f"RAG 预热完成（总耗时 {time.time()-t0:.1f}s）")
    except Exception as e:
        logger.error(f"RAG 预热失败: {e}", exc_info=True)
        _set_init_error(str(e))

    yield  # server 开始接收请求


try:
    # 真实运行时：pip 装的 mcp SDK 可用且未被本地 mcp 包屏蔽
    from mcp.server.fastmcp import FastMCP
except ImportError:  # pragma: no cover - 本地 mcp 包屏蔽 SDK 的兜底
    class FastMCP:  # type: ignore[no-redef]
        """FastMCP 占位实现（SDK 不可用时使用，仅保证可导入与可测）"""

        def __init__(self, name: str = "", lifespan: Any = None) -> None:
            self.name = name

        def tool(self, *args: Any, **kwargs: Any):
            if len(args) == 1 and callable(args[0]) and not kwargs:
                return args[0]

            def decorator(func):
                return func

            return decorator

        def run(self, *args: Any, **kwargs: Any) -> None:
            raise RuntimeError(
                "FastMCP SDK 不可用（本地 mcp 包屏蔽了 SDK），无法启动 MCP server"
            )


mcp = FastMCP("rag", lifespan=_lifespan)

# ── 主线程预 import 耗时模块（减少首次请求延迟）────────────────────
try:
    import chromadb  # noqa: F401
except ImportError:
    pass


async def search_docs_impl(query: str) -> str:
    """检索知识库文档，返回精选片段的 JSON 字符串（RAG 7 步流程步骤 1-4）

    状态判断 + 轻量化兜底：
    - _ready=True → 正常走 search_pipeline（预处理→向量Top8+BM25 Top8→rerank Top3）
    - _ready=False 且 init_error 有值 → 返回明确错误提示
    - _ready=False 且仍在加载 → 返回"未找到"，agent 侧降级纯 LLM

    返回：
    - 有结果: JSON 数组 [{"content":..., "source":..., "score":..., "rerank_score":...}, ...]
    - 无结果: "未找到相关文档"
    - 异常: "检索异常: ..."
    """
    if not _is_ready():
        err = _get_init_error()
        if err:
            return json.dumps(
                {
                    "error": "rag_unavailable",
                    "message": "知识库服务暂时不可用，请联系管理员",
                    "detail": err,
                },
                ensure_ascii=False,
            )
        return "未找到相关文档"

    from tools.rag.retriever import Retriever

    retriever = Retriever()

    try:
        # RAG 7 步流程步骤 1-4：预处理 → 向量+BM25 混合检索 → rerank 精筛
        results = await retriever.search_pipeline(query)
        if not results:
            return "未找到相关文档"
        return json.dumps(results, ensure_ascii=False)
    except Exception as e:
        logger.error(f"检索失败: {e}", exc_info=True)
        return f"检索异常: {e}"


@mcp.tool()
async def search_docs(query: str) -> str:
    """检索知识库文档

    Args:
        query: 检索查询
    """
    return await search_docs_impl(query)


if __name__ == "__main__":
    mcp.run()

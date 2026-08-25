"""硅基流动 Rerank 客户端

调用硅基流动 rerank API 对检索结果重排精筛：
    POST {base_url}/rerank
    Authorization: Bearer <api_key>
    Body: {
        "model": "BAAI/bge-reranker-v2-m3",
        "query": "...",
        "documents": ["...", "..."],
        "top_n": 3,
        "return_documents": false
    }
    Response: {"results": [{"index": 0, "relevance_score": 0.95}, ...]}

参考：https://docs.siliconflow.cn/api-reference/rerank

设计要点（与 embedding_client.py 一致）：
- 异步 httpx 客户端
- 失败分类：4xx 不重试；5xx + 网络错误指数退避重试
- 单例：get_reranker_client() 全局共享
- 错误抛出 RuntimeError：避免 RAG 模块触发 langgraph 链式 import
"""
from __future__ import annotations

import asyncio
from typing import Optional

import httpx

from config.log_config import get_logger
from config.settings import get_settings

logger = get_logger("rag.reranker")

# 默认 rerank 模型（硅基流动 BAAI/bge-reranker-v2-m3，中英文都支持）
DEFAULT_RERANK_MODEL = "BAAI/bge-reranker-v2-m3"


class SiliconflowReranker:
    """硅基流动 Rerank 客户端"""

    provider = "siliconflow"

    def __init__(
        self,
        api_key: str,
        model: str = DEFAULT_RERANK_MODEL,
        base_url: str = "https://api.siliconflow.cn/v1",
        *,
        timeout: float = 30.0,
        max_retries: int = 2,
        client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self._client = client or httpx.AsyncClient(timeout=timeout)

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _ensure_api_key(self) -> None:
        if not self.api_key or "please-replace-me" in self.api_key:
            raise RuntimeError(
                "SILICONFLOW_API_KEY 未配置（请到 https://cloud.siliconflow.cn/account/ak 申请）"
            )

    async def rerank(
        self,
        query: str,
        documents: list[str],
        top_n: Optional[int] = None,
    ) -> list[dict]:
        """对 documents 按 query 相关性重排

        Args:
            query: 查询文本
            documents: 候选文档文本列表
            top_n: 返回前 N 条（None 表示返回全部）

        Returns:
            [{"index": int, "relevance_score": float}, ...]
            index 指向传入 documents 的下标，按 relevance_score 倒序

        Raises:
            RuntimeError: API 调用失败（含重试后仍失败）
        """
        if not documents:
            return []
        self._ensure_api_key()

        url = f"{self.base_url}/rerank"
        payload: dict = {
            "model": self.model,
            "query": query,
            "documents": documents,
            "return_documents": False,
        }
        if top_n is not None:
            payload["top_n"] = top_n

        last_error: Optional[Exception] = None
        for attempt in range(self.max_retries + 1):
            try:
                resp = await self._client.post(
                    url, json=payload, headers=self._headers()
                )
            except (httpx.RequestError, httpx.HTTPError) as e:
                last_error = e
                if attempt < self.max_retries:
                    await asyncio.sleep(0.5 * (2 ** attempt))
                continue

            if 400 <= resp.status_code < 500:
                detail = resp.text[:300]
                raise RuntimeError(
                    f"硅基流动 Rerank 请求错误: HTTP {resp.status_code}, {detail}"
                )
            if resp.status_code >= 500:
                last_error = RuntimeError(
                    f"硅基流动 Rerank 服务端错误: HTTP {resp.status_code}"
                )
                if attempt < self.max_retries:
                    await asyncio.sleep(0.5 * (2 ** attempt))
                continue

            try:
                data = resp.json()
                results = data.get("results", [])
                # 标准化输出
                return [
                    {
                        "index": int(r["index"]),
                        "relevance_score": float(r["relevance_score"]),
                    }
                    for r in results
                ]
            except (KeyError, ValueError, TypeError) as e:
                last_error = e
                if attempt < self.max_retries:
                    await asyncio.sleep(0.5 * (2 ** attempt))
                continue

        raise RuntimeError(
            f"硅基流动 Rerank 调用失败（重试 {self.max_retries} 次）: {last_error}"
        )

    async def rerank_chunks(
        self,
        query: str,
        chunks: list[dict],
        top_n: Optional[int] = None,
    ) -> list[dict]:
        """对检索片段列表（dict 形式）重排

        Args:
            query: 查询文本
            chunks: 检索返回的片段列表，每项需有 "content" 字段
            top_n: 返回前 N 条

        Returns:
            原始 chunks 按 rerank 分数倒序排列，并在每个 dict 上加 "rerank_score" 字段
            若 rerank 失败，回退返回原 chunks（仅 top_n 截断）

        设计：rerank 失败不应阻塞 RAG 流程，回退到原始检索顺序。
        """
        if not chunks:
            return []

        documents = [c.get("content", "") for c in chunks]
        try:
            results = await self.rerank(query, documents, top_n=top_n)
        except RuntimeError as e:
            logger.warning(f"Rerank 失败，回退原始检索顺序: {e}")
            fallback = list(chunks)
            if top_n is not None:
                fallback = fallback[:top_n]
            return fallback

        # 按 rerank 结果重组：保留原始 dict 字段，叠加 rerank_score
        reranked: list[dict] = []
        for r in results:
            idx = r["index"]
            if 0 <= idx < len(chunks):
                item = dict(chunks[idx])
                item["rerank_score"] = round(r["relevance_score"], 4)
                reranked.append(item)
        return reranked

    async def close(self) -> None:
        await self._client.aclose()


# ------------------------------------------------------------------
# 全局单例
# ------------------------------------------------------------------

_client_singleton: Optional[SiliconflowReranker] = None


def get_reranker_client() -> SiliconflowReranker:
    """获取全局 rerank 客户端（单例）

    首次调用时根据 .env.dev 的 SILICONFLOW_API_KEY 构造。
    复用硅基流动 API key（embedding 与 rerank 同一账号）。
    """
    global _client_singleton
    if _client_singleton is None:
        s = get_settings()
        _client_singleton = SiliconflowReranker(
            api_key=s.SILICONFLOW_API_KEY,
            model=DEFAULT_RERANK_MODEL,
            base_url=s.EMBEDDING_BASE_URL,
            timeout=s.EMBEDDING_TIMEOUT,
        )
    return _client_singleton


def reset_reranker_client() -> None:
    """重置单例（测试用）"""
    global _client_singleton
    _client_singleton = None

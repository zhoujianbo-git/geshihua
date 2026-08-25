"""硅基流动 Embedding 客户端

调用 OpenAI 兼容协议：
    POST {base_url}/embeddings
    Authorization: Bearer <api_key>
    Body: {"input": str | list[str], "model": "...", "encoding_format": "float"}
    Response: {"object": "list", "data": [{"embedding": [...], "index": 0}, ...], "usage": {...}}

参考：https://api-docs.siliconflow.cn/docs/api/embeddings-post

设计要点：
- 异步 httpx 客户端（与 LLM 客户端保持一致风格）
- 失败分类：4xx 不重试（参数/权限错误）；5xx + 网络错误指数退避重试
- 批量调 API 时按 EMBEDDING_BATCH_SIZE 切片，避免单请求过大
- 单例：get_embedding_client() 全局共享一个 AsyncClient
- 错误抛出 RuntimeError：避免 RAG 模块触发 core/__init__.py 的 langgraph 链式 import
"""
from __future__ import annotations

import asyncio
from typing import Optional

import httpx

from config.log_config import get_logger
from config.settings import get_settings

logger = get_logger("rag.embedding_client")


class SiliconflowEmbedding:
    """硅基流动 Embedding 客户端（薄封装，HTTP 走 httpx 异步客户端）"""

    provider = "siliconflow"

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = "https://api.siliconflow.cn/v1",
        *,
        batch_size: int = 32,
        timeout: float = 30.0,
        max_retries: int = 2,
        client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.batch_size = batch_size
        self.timeout = timeout
        self.max_retries = max_retries
        # 支持注入 client 便于测试
        self._client = client or httpx.AsyncClient(timeout=timeout)

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _ensure_api_key(self) -> None:
        """检查 API key 是否已配置（占位符视为未配置）"""
        if not self.api_key or "please-replace-me" in self.api_key:
            raise RuntimeError(
                f"SILICONFLOW_API_KEY 未配置（请到 https://cloud.siliconflow.cn/account/ak 申请，"
                f"然后填到 .env.dev）"
            )

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """批量编码文本 → 嵌入向量列表（与输入顺序一致）

        内部按 batch_size 切片分批调 API，避免单请求过大触发 413/超时。
        每批内部仍按 index 排序拼回，确保多批合并后顺序正确。
        """
        if not texts:
            return []
        self._ensure_api_key()

        url = f"{self.base_url}/embeddings"
        all_vecs: list[list[float]] = []
        for i in range(0, len(texts), self.batch_size):
            batch = texts[i : i + self.batch_size]
            vecs = await self._embed_batch(url, batch)
            all_vecs.extend(vecs)
        return all_vecs

    async def _embed_batch(self, url: str, batch: list[str]) -> list[list[float]]:
        """单批 embedding 调用（带重试）"""
        payload = {
            "input": batch,
            "model": self.model,
            "encoding_format": "float",
        }
        last_error: Optional[Exception] = None
        for attempt in range(self.max_retries + 1):
            try:
                resp = await self._client.post(
                    url, json=payload, headers=self._headers()
                )
            except (httpx.RequestError, httpx.HTTPError) as e:
                # 网络/超时：可重试
                last_error = e
                if attempt < self.max_retries:
                    await asyncio.sleep(0.5 * (2 ** attempt))
                continue

            # 4xx：参数/权限/余额错误，不重试
            if 400 <= resp.status_code < 500:
                detail = resp.text[:300]
                raise RuntimeError(
                    f"硅基流动 Embedding 请求错误: HTTP {resp.status_code}, {detail}"
                )
            # 5xx：服务端错误，可重试
            if resp.status_code >= 500:
                last_error = RuntimeError(
                    f"硅基流动 Embedding 服务端错误: HTTP {resp.status_code}"
                )
                if attempt < self.max_retries:
                    await asyncio.sleep(0.5 * (2 ** attempt))
                continue

            # 解析
            try:
                data = resp.json()
                items = data["data"]
                # 按 index 排序后取 embedding，确保多批合并顺序正确
                items.sort(key=lambda x: x["index"])
                return [item["embedding"] for item in items]
            except (KeyError, ValueError, TypeError) as e:
                last_error = e
                if attempt < self.max_retries:
                    await asyncio.sleep(0.5 * (2 ** attempt))
                continue

        raise RuntimeError(
            f"硅基流动 Embedding 调用失败（重试 {self.max_retries} 次）: {last_error}"
        )

    async def embed_query(self, text: str) -> list[float]:
        """单条 query 编码便捷方法"""
        result = await self.embed_texts([text])
        return result[0]

    async def close(self) -> None:
        await self._client.aclose()


# ------------------------------------------------------------------
# 全局单例（与 llm_factory 模式一致）
# ------------------------------------------------------------------

_client_singleton: Optional[SiliconflowEmbedding] = None


def get_embedding_client() -> SiliconflowEmbedding:
    """获取全局 embedding 客户端（单例）

    首次调用时根据 .env.dev 的 SILICONFLOW_API_KEY/EMBEDDING_* 构造。
    """
    global _client_singleton
    if _client_singleton is None:
        s = get_settings()
        _client_singleton = SiliconflowEmbedding(
            api_key=s.SILICONFLOW_API_KEY,
            model=s.EMBEDDING_MODEL,
            base_url=s.EMBEDDING_BASE_URL,
            batch_size=s.EMBEDDING_BATCH_SIZE,
            timeout=s.EMBEDDING_TIMEOUT,
        )
    return _client_singleton


def reset_embedding_client() -> None:
    """重置单例（测试用）"""
    global _client_singleton
    _client_singleton = None

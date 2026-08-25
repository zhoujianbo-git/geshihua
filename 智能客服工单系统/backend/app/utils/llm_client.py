"""统一 LLM 调用封装（模板 utils/llm_client.py 的落地）。

所有 LLM / Embedding / Rerank 调用必须走这里，业务代码不直接 import httpx。
支持：
- chat(): LLM 对话补全
- embed_texts(): Embedding
- rerank(): Rerank
- 多供应商 fallback：get_llm() 支持切换模型
"""
from __future__ import annotations

from functools import lru_cache
from typing import Any

import httpx

from app.config import get_settings


class LLMClient:
    """OpenAI 兼容客户端（bbgate 网关），统一管理三个端点。

    - chat(): /chat/completions
    - embed_texts(): /embeddings
    - rerank(): /rerank
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        chat_model: str,
        embed_model: str,
        rerank_model: str,
        timeout: float = 90.0,
        embed_api_key: str | None = None,
        rerank_api_key: str | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.chat_model = chat_model
        self.embed_model = embed_model
        self.rerank_model = rerank_model
        self.timeout = timeout
        # 独立端点 key（未提供时回退到通用 api_key）
        self.embed_api_key = embed_api_key or api_key
        self.rerank_api_key = rerank_api_key or api_key

    # ------------------------------------------------------------------
    # LLM 对话
    # ------------------------------------------------------------------

    def chat(
        self,
        system: str,
        user: str,
        temperature: float = 0.3,
        model: str | None = None,
    ) -> str:
        """对话补全 → 文本。"""
        data = self._post(
            "/chat/completions",
            {
                "model": model or self.chat_model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "temperature": temperature,
            },
        )
        return data["choices"][0]["message"]["content"].strip()

    # ------------------------------------------------------------------
    # Embedding
    # ------------------------------------------------------------------

    def embed_texts(self, texts: list[str], model: str | None = None) -> list[list[float]]:
        """批量文本 → 向量列表。"""
        if not texts:
            return []
        data = self._post(
            "/embeddings",
            {"model": model or self.embed_model, "input": texts},
        )
        return [item["embedding"] for item in data["data"]]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_texts([text])[0]

    # ------------------------------------------------------------------
    # Rerank
    # ------------------------------------------------------------------

    def rerank(
        self,
        query: str,
        documents: list[str],
        top_n: int | None = None,
        model: str | None = None,
    ) -> list[tuple[int, float]]:
        """重排序 → [(index, score)]（按分数降序）。

        Args:
            documents: 待排序文档列表
        Returns:
            按相关度降序的 [(原始index, relevance_score)]
        """
        if not documents:
            return []
        payload: dict[str, Any] = {
            "model": model or self.rerank_model,
            "query": query,
            "documents": documents,
        }
        if top_n is not None:
            payload["top_n"] = top_n
        data = self._post("/rerank", payload)
        ranked = [(item["index"], float(item.get("relevance_score", 0.0))) for item in data.get("results", [])]
        ranked.sort(key=lambda x: x[1], reverse=True)
        return ranked

    # ------------------------------------------------------------------
    # 内部
    # ------------------------------------------------------------------

    def _post(self, path: str, json_body: dict) -> dict:
        # 按端点选 key：embedding/rerank 用独立 key，其余用通用 key
        if path.startswith("/embeddings"):
            key = self.embed_api_key
        elif path.startswith("/rerank"):
            key = self.rerank_api_key
        else:
            key = self.api_key
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(
                f"{self.base_url}{path}",
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json",
                },
                json=json_body,
            )
            resp.raise_for_status()
            return resp.json()


@lru_cache
def get_llm() -> LLMClient:
    s = get_settings()
    if not s.llm_api_key:
        raise RuntimeError("LLM_API_KEY 未配置，请检查 .env")
    return LLMClient(
        base_url=s.llm_base_url,
        api_key=s.llm_api_key,
        chat_model=s.llm_primary_model,
        embed_model=s.embedding_model,
        rerank_model=s.rerank_model,
        timeout=max(s.llm_timeout_seconds, 60),
        embed_api_key=s.embedding_api_key or None,
        rerank_api_key=s.rerank_api_key or None,
    )


def reload_config() -> None:
    """配置热重载：清空所有缓存，下次调用读最新 config.yaml/.env。

    用于运维场景：改了 config.yaml 后调用本函数，无需重启服务。
    """
    from app.config import get_settings

    get_settings.cache_clear()
    get_llm.cache_clear()
    # 其他模块的缓存（embedder/reranker/vector_store）一并清
    try:
        from app.core.rag.pipeline.embedder import get_embedder
        get_embedder.cache_clear()
    except ImportError:
        pass
    try:
        from app.core.rag.retrieval.reranker import get_reranker
        get_reranker.cache_clear()
    except ImportError:
        pass
    try:
        from app.core.rag.pipeline.vector_store import get_vector_store
        get_vector_store.cache_clear()
    except ImportError:
        pass

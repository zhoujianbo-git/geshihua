"""Embedding 封装：委托统一 LLMClient（utils/llm_client.py）。

业务代码不直接碰 httpx——全部走统一客户端，参数来自 config.yaml + .env。
"""
from __future__ import annotations

from functools import lru_cache

from app.config import get_settings
from app.utils.llm_client import LLMClient, get_llm


class Embedder:
    """Embedding 客户端（薄封装：只暴露语义方法，HTTP 走统一 LLMClient）。"""

    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return self._llm.embed_texts(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._llm.embed_query(text)


@lru_cache
def get_embedder() -> Embedder:
    s = get_settings()
    if not s.embedding_api_key:
        raise RuntimeError("EMBEDDING_API_KEY 未配置，请检查 .env")
    return Embedder(get_llm())

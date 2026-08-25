"""DeepSeek LLM 封装

继承 OpenAICompatibleLLM 的调用逻辑，仅覆盖 provider 与默认 base_url。
"""

from __future__ import annotations

from typing import Optional

import httpx

from llm_adapter.openai_compatible_llm import OpenAICompatibleLLM


class DeepSeekLLM(OpenAICompatibleLLM):
    """DeepSeek LLM 实现

    https://api.deepseek.com
    """

    provider = "deepseek"

    def __init__(
        self,
        api_key: str,
        model: str = "deepseek-chat",
        base_url: str = "https://api.deepseek.com",
        *,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        timeout: float = 30.0,
        max_retries: int = 2,
        client: Optional[httpx.AsyncClient] = None,
    ):
        super().__init__(
            api_key, model, base_url,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
            max_retries=max_retries,
            client=client,
        )

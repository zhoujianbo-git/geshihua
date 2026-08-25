"""通义千问 LLM 封装

继承 OpenAICompatibleLLM 的调用逻辑，仅覆盖 provider 与默认 base_url。
"""

from __future__ import annotations

from typing import Optional

import httpx

from llm_adapter.openai_compatible_llm import OpenAICompatibleLLM
from llm_adapter.token_counter import estimate_messages_tokens


class QwenLLM(OpenAICompatibleLLM):
    """通义千问 LLM 实现

    https://dashscope.aliyuncs.com/compatible-mode/v1
    """

    provider = "qwen"

    def __init__(
        self,
        api_key: str,
        model: str = "qwen-turbo",
        base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1",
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

    def count_tokens(self, messages: list[dict[str, str]]) -> int:
        return estimate_messages_tokens(messages)

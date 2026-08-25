"""LLM 统一抽象基类

所有 LLM 实现继承此类，业务代码面向 LLMBase 编程，切换模型无需改动。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional


class LLMBase(ABC):
    """LLM 抽象基类

    子类需实现 chat 与 count_tokens。
    """

    provider: str = "base"

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = "",
        *,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        timeout: float = 30.0,
        max_retries: int = 2,
    ):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.max_retries = max_retries

    @abstractmethod
    async def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> str:
        """对话接口

        Args:
            messages: [{"role": "system"/"user"/"assistant", "content": "..."}]
            temperature: 覆盖默认温度
            max_tokens: 覆盖默认最大 token

        Returns:
            LLM 回复文本
        """
        ...

    @abstractmethod
    def count_tokens(self, messages: list[dict[str, str]]) -> int:
        """估算 messages 的 token 数"""
        ...

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} provider={self.provider} model={self.model}>"

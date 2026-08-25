"""OpenAI 兼容接口 LLM 基类

所有遵循 OpenAI Chat Completions API 协议的 LLM 服务均可继承此类，
只需覆盖 provider 名称与默认 base_url。

子类示例：DoubaoLLM、DeepSeekLLM、QwenLLM
"""

from __future__ import annotations

import asyncio
from typing import Any, Optional

import httpx

from config.log_config import get_logger
from core.exceptions import LLMError
from llm_adapter.llm_base import LLMBase
from llm_adapter.token_counter import estimate_messages_tokens

logger = get_logger("llm.openai_compatible")


class OpenAICompatibleLLM(LLMBase):
    """OpenAI 兼容 LLM 基类

    通过 OpenAI 兼容接口调用：
    POST {base_url}/chat/completions
    Headers: Authorization: Bearer {api_key}
    Body: {"model": ..., "messages": ..., "temperature": ..., "max_tokens": ...}
    """

    provider = "openai"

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
        client: Optional[httpx.AsyncClient] = None,
    ):
        super().__init__(
            api_key, model, base_url,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
            max_retries=max_retries,
        )
        # 支持注入 client 便于测试
        self._client = client or httpx.AsyncClient(timeout=timeout)

    async def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> str:
        """调用对话接口

        失败时按 max_retries 指数退避重试，最终失败抛 LLMError。
        """
        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature if temperature is not None else self.temperature,
            "max_tokens": max_tokens if max_tokens is not None else self.max_tokens,
        }
        payload.update(kwargs)
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        last_error: Optional[Exception] = None
        for attempt in range(self.max_retries + 1):
            try:
                resp = await self._client.post(url, json=payload, headers=headers)
            except (httpx.RequestError, httpx.HTTPError) as e:
                # 网络错误：可重试
                last_error = e
                if attempt < self.max_retries:
                    await asyncio.sleep(0.5 * (2 ** attempt))
                continue

            # 4xx 错误：不重试，直接抛出
            if 400 <= resp.status_code < 500:
                detail = resp.text[:200]
                raise LLMError(
                    f"{self.provider} 请求错误: HTTP {resp.status_code}, {detail}",
                    provider=self.provider,
                )
            # 5xx 错误：可重试
            if resp.status_code >= 500:
                last_error = LLMError(
                    f"{self.provider} 服务端错误: HTTP {resp.status_code}",
                    provider=self.provider,
                )
                if attempt < self.max_retries:
                    await asyncio.sleep(0.5 * (2 ** attempt))
                continue

            # 解析响应
            try:
                data = resp.json()
                choice = data["choices"][0]
                content = choice["message"]["content"]
                finish_reason = choice.get("finish_reason", "unknown")
                usage = data.get("usage", {})
                # content 为 None 时返回空字符串（LLM 尝试 tool_call 的场景）
                result = content or ""
                # 日志：finish_reason + token 用量，便于排查截断问题
                prompt_tokens = usage.get("prompt_tokens", "?")
                completion_tokens = usage.get("completion_tokens", "?")
                logger.info(
                    f"LLM 响应: finish_reason={finish_reason}, "
                    f"prompt_tokens={prompt_tokens}, "
                    f"completion_tokens={completion_tokens}, "
                    f"reply_len={len(result)}"
                )
                if finish_reason == "length":
                    logger.warning(
                        f"回复被 max_tokens 截断！completion_tokens={completion_tokens}, "
                        f"max_tokens={self.max_tokens}"
                    )
                # 回复异常短时，打印完整响应结构便于排查
                if len(result) < 50:
                    msg_obj = choice.get("message", {})
                    logger.warning(
                        f"LLM 回复异常短（{len(result)} 字符），完整响应: "
                        f"finish_reason={finish_reason}, "
                        f"message_keys={list(msg_obj.keys())}, "
                        f"has_reasoning={'reasoning_content' in msg_obj}, "
                        f"usage={usage}"
                    )
                return result
            except (KeyError, ValueError) as e:
                last_error = e
                if attempt < self.max_retries:
                    await asyncio.sleep(0.5 * (2 ** attempt))
                continue

        raise LLMError(
            f"{self.provider} 调用失败（重试 {self.max_retries} 次）: {last_error}",
            provider=self.provider,
        )

    def count_tokens(self, messages: list[dict[str, str]]) -> int:
        return estimate_messages_tokens(messages)

    async def close(self) -> None:
        await self._client.aclose()


class DoubaoLLM(OpenAICompatibleLLM):
    """豆包（火山引擎）LLM

    https://ark.cn-beijing.volces.com/api/v3
    """

    provider = "doubao"

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = "https://ark.cn-beijing.volces.com/api/v3",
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

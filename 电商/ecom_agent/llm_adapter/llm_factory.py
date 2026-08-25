"""LLM 工厂

根据 provider 名称创建对应 LLM 实例，业务代码无需关心具体厂商。
切换模型只需改配置，无需改动业务代码。
"""

from __future__ import annotations

from typing import Optional

from config.settings import settings
from core.exceptions import ConfigError, LLMError
from llm_adapter.deepseek_llm import DeepSeekLLM
from llm_adapter.openai_compatible_llm import DoubaoLLM
from llm_adapter.llm_base import LLMBase
from llm_adapter.qwen_llm import QwenLLM


# 已注册的 provider -> 构造器
_PROVIDERS = {
    "deepseek": DeepSeekLLM,
    "doubao": DoubaoLLM,
    "qwen": QwenLLM,
}


def register_provider(name: str, cls: type[LLMBase]) -> None:
    """注册新的 LLM provider"""
    _PROVIDERS[name] = cls


def create_llm(
    provider: Optional[str] = None,
    *,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    base_url: Optional[str] = None,
    **kwargs,
) -> LLMBase:
    """创建 LLM 实例

    Args:
        provider: 厂商名（deepseek/doubao/qwen），默认从 settings 读取
        api_key: API Key，默认从 settings 读取
        model: 模型名，默认从 settings 读取
        base_url: 接口地址，默认从 settings 读取
        **kwargs: 透传给 LLM 构造器（temperature/max_tokens 等）

    Raises:
        ConfigError: provider 未注册或缺少必要配置
    """
    provider = provider or _detect_provider_from_model(model or settings.LLM_MODEL)
    if provider not in _PROVIDERS:
        raise ConfigError(f"未注册的 LLM provider: {provider}，已注册: {list(_PROVIDERS.keys())}")

    cls = _PROVIDERS[provider]
    final_key = api_key or settings.DEEPSEEK_API_KEY
    final_model = model or settings.LLM_MODEL
    final_url = base_url or settings.LLM_BASE_URL

    if not final_key:
        raise ConfigError(f"缺少 API Key: provider={provider}")

    return cls(
        api_key=final_key,
        model=final_model,
        base_url=final_url,
        temperature=kwargs.pop("temperature", settings.LLM_TEMPERATURE),
        max_tokens=kwargs.pop("max_tokens", settings.LLM_MAX_TOKENS),
        **kwargs,
    )


def _detect_provider_from_model(model: str) -> str:
    """根据模型名前缀推断 provider"""
    model_lower = model.lower()
    if model_lower.startswith("deepseek"):
        return "deepseek"
    if model_lower.startswith("doubao"):
        return "doubao"
    if model_lower.startswith("qwen"):
        return "qwen"
    # 默认用 deepseek
    return "deepseek"


def list_providers() -> list[str]:
    return list(_PROVIDERS.keys())

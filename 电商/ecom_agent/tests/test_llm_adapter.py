"""LLM 适配层测试

使用 MockTransport 注入 httpx，避免真实网络调用。
"""
import httpx
import pytest

from core.exceptions import ConfigError, LLMError
from llm_adapter.openai_compatible_llm import OpenAICompatibleLLM, DoubaoLLM
from llm_adapter.deepseek_llm import DeepSeekLLM
from llm_adapter.llm_base import LLMBase
from llm_adapter.llm_factory import (
    create_llm, register_provider, list_providers,
    _detect_provider_from_model,
)
from llm_adapter.qwen_llm import QwenLLM
from llm_adapter.token_counter import (
    estimate_text_tokens, estimate_messages_tokens,
    is_over_limit, trim_messages,
)


# ========== token_counter 测试 ==========

def test_estimate_text_tokens_empty():
    assert estimate_text_tokens("") == 0

def test_estimate_text_tokens_chinese():
    # 4 个中文字符 * 1.5 = 6 token
    assert estimate_text_tokens("你好世界") == 6

def test_estimate_text_tokens_english():
    # "hello" 5 字符 * 0.25 = 1.25 -> 2
    assert estimate_text_tokens("hello") == 2

def test_estimate_text_tokens_mixed():
    tokens = estimate_text_tokens("你好 hello")
    assert tokens > 0

def test_estimate_messages_tokens():
    msgs = [{"role": "user", "content": "你好"}]
    tokens = estimate_messages_tokens(msgs)
    # 4(结构) + 1.5(中文*1) + 0.25(role) + 2(结尾) ≈ 8
    assert tokens > 0

def test_is_over_limit_false():
    msgs = [{"role": "user", "content": "短消息"}]
    over, used = is_over_limit(msgs, limit=6000, reserved=1024)
    assert over is False
    assert used > 0

def test_is_over_limit_true():
    msgs = [{"role": "user", "content": "x" * 10000}]
    over, used = is_over_limit(msgs, limit=100, reserved=50)
    assert over is True

def test_trim_messages_no_change_when_under_limit():
    msgs = [
        {"role": "system", "content": "你是助手"},
        {"role": "user", "content": "你好"},
    ]
    result = trim_messages(msgs, limit=6000, reserved=1024)
    assert len(result) == 2

def test_trim_messages_keeps_system():
    msgs = [
        {"role": "system", "content": "你是助手"},
        {"role": "user", "content": "x" * 5000},
        {"role": "assistant", "content": "y" * 5000},
        {"role": "user", "content": "最新消息"},
    ]
    result = trim_messages(msgs, limit=200, reserved=50)
    # system 应该保留
    assert any(m["role"] == "system" for m in result)
    # 最新消息应该保留
    assert result[-1]["content"] == "最新消息"

def test_trim_messages_empty():
    assert trim_messages([]) == []


# ========== OpenAICompatibleLLM 测试（通过 DoubaoLLM 验证基类逻辑） ==========

def _make_mock_client(handler):
    transport = httpx.MockTransport(handler)
    return httpx.AsyncClient(transport=transport, timeout=5.0)


async def test_doubao_chat_success():
    def handler(request):
        return httpx.Response(200, json={
            "choices": [{"message": {"content": "你好，我是豆包"}}]
        })

    client = _make_mock_client(handler)
    llm = DoubaoLLM("sk-test", "doubao-lite", client=client, max_retries=0)
    result = await llm.chat([{"role": "user", "content": "你好"}])
    assert result == "你好，我是豆包"
    await client.aclose()


async def test_doubao_chat_4xx_no_retry():
    call_count = 0
    def handler(request):
        nonlocal call_count
        call_count += 1
        return httpx.Response(401, text="unauthorized")

    client = _make_mock_client(handler)
    llm = DoubaoLLM("sk-test", "doubao-lite", client=client, max_retries=3)
    with pytest.raises(LLMError) as exc_info:
        await llm.chat([{"role": "user", "content": "hi"}])
    assert "401" in str(exc_info.value)
    assert call_count == 1  # 4xx 不重试
    await client.aclose()


async def test_doubao_chat_5xx_retries():
    call_count = 0
    def handler(request):
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            return httpx.Response(503, text="service unavailable")
        return httpx.Response(200, json={
            "choices": [{"message": {"content": "恢复成功"}}]
        })

    client = _make_mock_client(handler)
    llm = DoubaoLLM("sk-test", "doubao-lite", client=client, max_retries=3)
    result = await llm.chat([{"role": "user", "content": "hi"}])
    assert result == "恢复成功"
    assert call_count == 3
    await client.aclose()


async def test_doubao_chat_network_error_retries():
    call_count = 0
    def handler(request):
        nonlocal call_count
        call_count += 1
        if call_count < 2:
            raise httpx.ConnectError("connection refused")
        return httpx.Response(200, json={
            "choices": [{"message": {"content": "网络恢复"}}]
        })

    client = _make_mock_client(handler)
    llm = DoubaoLLM("sk-test", "doubao-lite", client=client, max_retries=3)
    result = await llm.chat([{"role": "user", "content": "hi"}])
    assert result == "网络恢复"
    await client.aclose()


async def test_doubao_chat_all_retries_exhausted():
    def handler(request):
        return httpx.Response(503, text="service unavailable")

    client = _make_mock_client(handler)
    llm = DoubaoLLM("sk-test", "doubao-lite", client=client, max_retries=1)
    with pytest.raises(LLMError) as exc_info:
        await llm.chat([{"role": "user", "content": "hi"}])
    assert "重试" in str(exc_info.value)
    await client.aclose()


async def test_doubao_chat_invalid_response():
    def handler(request):
        return httpx.Response(200, json={"unexpected": "format"})

    client = _make_mock_client(handler)
    llm = DoubaoLLM("sk-test", "doubao-lite", client=client, max_retries=0)
    with pytest.raises(LLMError):
        await llm.chat([{"role": "user", "content": "hi"}])
    await client.aclose()


async def test_chat_content_null_returns_empty():
    """LLM 返回 content=null（tool_call 场景）时应返回空字符串"""
    def handler(request):
        return httpx.Response(200, json={
            "choices": [{"message": {"content": None}}]
        })

    client = _make_mock_client(handler)
    llm = DoubaoLLM("sk-test", "doubao-lite", client=client, max_retries=0)
    result = await llm.chat([{"role": "user", "content": "hi"}])
    assert result == ""
    await client.aclose()


def test_doubao_count_tokens():
    llm = DoubaoLLM("sk-test", "doubao-lite", max_retries=0)
    tokens = llm.count_tokens([{"role": "user", "content": "你好"}])
    assert tokens > 0


def test_doubao_provider_name():
    llm = DoubaoLLM("sk-test", "doubao-lite")
    assert llm.provider == "doubao"


def test_doubao_base_url_strips_trailing_slash():
    llm = DoubaoLLM("sk-test", "doubao-lite", base_url="https://api.example.com/v1/")
    assert llm.base_url == "https://api.example.com/v1"


def test_doubao_inherits_openai_compatible():
    llm = DoubaoLLM("sk-test", "doubao-lite")
    assert isinstance(llm, OpenAICompatibleLLM)
    assert isinstance(llm, LLMBase)


# ========== DeepSeekLLM 测试 ==========

def test_deepseek_provider_name():
    llm = DeepSeekLLM("sk-test", "deepseek-chat")
    assert llm.provider == "deepseek"


def test_deepseek_default_base_url():
    llm = DeepSeekLLM("sk-test", "deepseek-chat")
    assert "deepseek.com" in llm.base_url


def test_deepseek_inherits_openai_compatible():
    llm = DeepSeekLLM("sk-test", "deepseek-chat")
    assert isinstance(llm, OpenAICompatibleLLM)
    assert isinstance(llm, LLMBase)


# ========== QwenLLM 测试 ==========

def test_qwen_provider_name():
    llm = QwenLLM("sk-test", "qwen-turbo")
    assert llm.provider == "qwen"


def test_qwen_inherits_openai_compatible():
    llm = QwenLLM("sk-test", "qwen-turbo")
    assert isinstance(llm, OpenAICompatibleLLM)
    assert isinstance(llm, LLMBase)


def test_qwen_default_base_url():
    llm = QwenLLM("sk-test", "qwen-turbo")
    assert "dashscope" in llm.base_url


# ========== llm_factory 测试 ==========

def test_create_llm_deepseek_explicit():
    llm = create_llm("deepseek", api_key="sk-test", model="deepseek-chat")
    assert isinstance(llm, DeepSeekLLM)
    assert llm.model == "deepseek-chat"


def test_create_llm_doubao_explicit():
    llm = create_llm("doubao", api_key="sk-test", model="doubao-lite")
    assert isinstance(llm, DoubaoLLM)
    assert llm.model == "doubao-lite"


def test_create_llm_qwen_explicit():
    llm = create_llm("qwen", api_key="sk-test", model="qwen-turbo")
    assert isinstance(llm, QwenLLM)


def test_create_llm_from_settings():
    # 默认从 settings 读取（deepseek-v4-flash -> deepseek）
    llm = create_llm()
    assert isinstance(llm, DeepSeekLLM)


def test_create_llm_detect_provider_from_model():
    assert _detect_provider_from_model("deepseek-chat") == "deepseek"
    assert _detect_provider_from_model("deepseek-v4-flash") == "deepseek"
    assert _detect_provider_from_model("doubao-pro") == "doubao"
    assert _detect_provider_from_model("qwen-turbo") == "qwen"
    assert _detect_provider_from_model("unknown") == "deepseek"


def test_create_llm_unknown_provider_raises():
    with pytest.raises(ConfigError):
        create_llm("unknown_provider", api_key="sk-test")


def test_create_llm_missing_key_raises():
    # 临时清空 key
    from config.settings import settings
    orig_key = settings.DEEPSEEK_API_KEY
    settings.DEEPSEEK_API_KEY = ""
    try:
        with pytest.raises(ConfigError):
            create_llm("deepseek")
    finally:
        settings.DEEPSEEK_API_KEY = orig_key


def test_list_providers():
    providers = list_providers()
    assert "deepseek" in providers
    assert "doubao" in providers
    assert "qwen" in providers


def test_register_custom_provider():
    class FakeLLM(LLMBase):
        provider = "fake"
        async def chat(self, messages, **kwargs):
            return "fake"
        def count_tokens(self, messages):
            return 0

    register_provider("fake", FakeLLM)
    assert "fake" in list_providers()
    llm = create_llm("fake", api_key="sk-test", model="fake-model")
    assert isinstance(llm, FakeLLM)

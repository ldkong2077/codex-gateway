"""Adapter tests - 厂商适配器测试"""
import pytest

from codex_gateway.config import PROVIDER_PRESETS, SUPPORTED_MODELS, SUPPORTED_PROVIDERS, _normalize_api_url, _validate_model_name, infer_provider

# ============================================================================
# config tests (URL normalization, model validation)
# ============================================================================

def test_url_normalization_minimax():
    """URL normalization for MiniMax"""
    assert _normalize_api_url('https://api.minimaxi.com', 'minimax') == 'https://api.minimaxi.com/v1/chat/completions'
    assert _normalize_api_url('https://api.minimaxi.com/v1', 'minimax') == 'https://api.minimaxi.com/v1/chat/completions'
    assert _normalize_api_url('https://api.minimaxi.com/v1/chat/completions', 'minimax') == 'https://api.minimaxi.com/v1/chat/completions'


def test_url_normalization_deepseek():
    """URL normalization for DeepSeek"""
    assert _normalize_api_url('https://api.deepseek.com') == 'https://api.deepseek.com/v1/chat/completions'
    assert _normalize_api_url('https://api.deepseek.com/v1') == 'https://api.deepseek.com/v1/chat/completions'
    assert _normalize_api_url('https://api.deepseek.com/v1/chat/completions') == 'https://api.deepseek.com/v1/chat/completions'


def test_url_normalization_versioned_domestic_bases():
    """URL normalization should preserve provider API versions beyond v1"""
    assert _normalize_api_url('https://open.bigmodel.cn/api/paas/v4', 'glm') == 'https://open.bigmodel.cn/api/paas/v4/chat/completions'
    assert _normalize_api_url('https://ark.cn-beijing.volces.com/api/v3', 'doubao') == 'https://ark.cn-beijing.volces.com/api/v3/chat/completions'
    assert _normalize_api_url('https://qianfan.baidubce.com/v2', 'ernie') == 'https://qianfan.baidubce.com/v2/chat/completions'


def test_supported_models():
    """SUPPORTED_MODELS should be deepseek models"""
    assert SUPPORTED_MODELS == ('deepseek-v4-flash', 'deepseek-v4-pro')


def test_validate_model_name_deepseek():
    """Model name validation for DeepSeek"""
    assert _validate_model_name('deepseek-v4-flash') == 'deepseek-v4-flash'
    assert _validate_model_name('deepseek-v4-pro') == 'deepseek-v4-pro'


def test_validate_model_name_other_providers():
    """Model name validation for other providers"""
    assert _validate_model_name('MiniMax-M2.7', 'minimax') == 'MiniMax-M2.7'
    assert _validate_model_name('glm-4.6', 'glm') == 'glm-4.6'
    assert _validate_model_name('kimi-k2.6', 'kimi') == 'kimi-k2.6'
    assert _validate_model_name('mimo-v2.5-pro', 'mimo') == 'mimo-v2.5-pro'


def test_domestic_provider_presets():
    """国内云厂商预设应可被配置并自动归一化到 chat completions 地址"""
    expected = {
        "deepseek",
        "minimax",
        "glm",
        "kimi",
        "mimo",
        "qwen",
        "doubao",
        "ernie",
        "hunyuan",
        "siliconflow",
    }
    assert expected.issubset(set(SUPPORTED_PROVIDERS))
    for provider in expected:
        preset = PROVIDER_PRESETS[provider]
        assert preset["default_api_base"]
        assert _normalize_api_url("", provider).endswith("/chat/completions")


def test_infer_provider_shared_registry():
    """Provider inference should be centralized and cover local providers"""
    assert infer_provider(api_url="https://api.deepseek.com/v1") == "deepseek"
    assert infer_provider(api_url="http://localhost:11434") == "ollama"
    assert infer_provider(provider="glm", model="anything") == "glm"


def test_validate_model_name_rejects_invalid():
    """Model name validation rejects invalid DeepSeek models"""
    with pytest.raises(ValueError):
        _validate_model_name('deepseek-chat')


# ============================================================================
# Adapter tests
# ============================================================================

def test_deepseek_adapter():
    """DeepSeek 适配器 - reasoning_split 不应被注入"""
    from codex_gateway.converter import request_to_chat

    body = {
        'model': 'deepseek-v4-flash',
        'input': [{'role': 'user', 'content': 'hi'}]
    }
    chat = request_to_chat(body)
    # DeepSeek 不应该注入 reasoning_split
    assert 'extra_body' not in chat or not chat['extra_body'].get('reasoning_split')


def test_deepseek_adapter_thinking_mode():
    """DeepSeek 适配器 - thinking mode 映射"""
    from codex_gateway.converter import request_to_chat

    body = {
        'model': 'deepseek-v4-pro',
        'model_reasoning_effort': 'xhigh',
        'input': [{'role': 'user', 'content': 'hi'}],
    }
    chat = request_to_chat(body)
    assert chat.get('thinking') == {'type': 'enabled'}
    assert chat.get('reasoning_effort') == 'max'


def test_deepseek_adapter_extra_body_promotion():
    """DeepSeek 适配器 - extra_body 字段提升"""
    from codex_gateway.converter import request_to_chat

    body = {
        'model': 'deepseek-v4-flash',
        'extra_body': {'user_id': 'user-123', 'custom_param': 'kept'},
        'input': [{'role': 'user', 'content': 'hi'}],
    }
    chat = request_to_chat(body)
    assert chat.get('user_id') == 'user-123'
    assert chat.get('custom_param') == 'kept'
    assert 'extra_body' not in chat


def test_glm_adapter():
    """GLM 适配器 - 透传模式"""
    from codex_gateway.converter import request_to_chat

    body = {
        'model': 'glm-4.6',
        '_provider': 'glm',
        'input': [{'role': 'user', 'content': 'hi'}],
    }
    chat = request_to_chat(body)
    assert chat['model'] == 'glm-4.6'
    assert chat['messages'][0]['role'] == 'user'


def test_minimax_adapter():
    """MiniMax 适配器 - 厂商特定选项"""
    from codex_gateway.converter import request_to_chat

    body = {
        '_provider': 'minimax',
        'model': 'MiniMax-M2.7',
        'temperature': 0,
        'instructions': 'system rules',
        'input': [{'role': 'user', 'content': 'hi'}],
    }
    chat = request_to_chat(body)
    # MiniMax 要求 temperature >= 1.0
    assert chat['temperature'] == 1.0
    # MiniMax 注入 reasoning_split
    assert chat.get('extra_body', {}).get('reasoning_split')
    # system prompt 被前置到首条消息
    assert chat['messages'][0]['role'] == 'user'
    assert chat['messages'][0]['content'].startswith('system rules')


def test_generic_adapter():
    """通用适配器 - OpenAI 兼容接口"""
    from codex_gateway.converter import request_to_chat

    body = {
        '_provider': 'generic',
        'model': 'gpt-4',
        'input': [{'role': 'user', 'content': 'hi'}],
    }
    chat = request_to_chat(body)
    assert chat['model'] == 'gpt-4'
    assert chat['messages'][0]['role'] == 'user'
    assert chat['messages'][0]['content'] == 'hi'


def test_domestic_openai_compatible_adapters():
    """新增国内厂商默认按 OpenAI-compatible 透传处理"""
    from codex_gateway.converter import request_to_chat

    for provider, model in [
        ("kimi", "kimi-k2.6"),
        ("mimo", "mimo-v2.5-pro"),
        ("qwen", "qwen3-coder-plus"),
        ("doubao", "endpoint-id"),
        ("ernie", "ernie-5.0"),
        ("hunyuan", "hunyuan-turbos-latest"),
        ("siliconflow", "deepseek-ai/DeepSeek-V3.2"),
    ]:
        chat = request_to_chat({
            '_provider': provider,
            'model': model,
            'input': [{'role': 'user', 'content': 'hi'}],
        })
        assert chat['model'] == model
        assert chat['messages'][0] == {'role': 'user', 'content': 'hi'}


def test_ollama_adapter():
    """Ollama 适配器"""
    from codex_gateway.converter import request_to_chat

    body = {
        '_provider': 'ollama',
        'model': 'llama3',
        'input': [{'role': 'user', 'content': 'hello'}],
    }
    chat = request_to_chat(body)
    assert chat['model'] == 'llama3'


def test_lmstudio_adapter():
    """LM Studio 适配器"""
    from codex_gateway.converter import request_to_chat

    body = {
        '_provider': 'lmstudio',
        'model': 'local-model',
        'input': [{'role': 'user', 'content': 'hello'}],
    }
    chat = request_to_chat(body)
    assert chat['model'] == 'local-model'


def test_jan_adapter():
    """Jan 适配器"""
    from codex_gateway.converter import request_to_chat

    body = {
        '_provider': 'jan',
        'model': 'local-model',
        'input': [{'role': 'user', 'content': 'hello'}],
    }
    chat = request_to_chat(body)
    assert chat['model'] == 'local-model'

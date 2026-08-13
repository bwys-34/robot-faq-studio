"""测试 LLM 客户端：Provider 预设映射与参数透传"""
from types import SimpleNamespace

from src.llm_client import (
    OpenAICompatClient, MockClient, PROVIDER_PRESETS, create_client,
)


def test_provider_presets_has_expected_keys():
    """预设表应包含全部 Provider，且每项有必需字段"""
    for name in ["deepseek", "mock", "豆包", "通义", "智谱"]:
        assert name in PROVIDER_PRESETS
        assert "base_url" in PROVIDER_PRESETS[name]
        assert "models" in PROVIDER_PRESETS[name]
        assert "default_model" in PROVIDER_PRESETS[name]
        assert "default_temperature" in PROVIDER_PRESETS[name]


def test_create_client_returns_mock_for_mock():
    """mock 走 MockClient，不联网"""
    client = create_client({"provider": "mock"})
    assert isinstance(client, MockClient)


def test_create_client_uses_preset_defaults():
    """不传 base_url/model 时自动用预设默认值"""
    client = create_client({"provider": "deepseek", "api_key": "sk-test"})
    assert isinstance(client, OpenAICompatClient)
    assert client.model == PROVIDER_PRESETS["deepseek"]["default_model"]
    assert client.base_url == PROVIDER_PRESETS["deepseek"]["base_url"]
    assert client.temperature == PROVIDER_PRESETS["deepseek"]["default_temperature"]


def test_openai_generate_passes_temperature_and_max_tokens(monkeypatch):
    """generate 应把温度/最大token 透传给 openai 接口（用假客户端，不联网）"""
    captured = {}

    class FakeOpenAI:
        def __init__(self, *a, **k):
            pass

        @property
        def chat(self):
            return self

        @property
        def completions(self):
            return self

        def create(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content="ok"))]
            )

    monkeypatch.setattr("openai.OpenAI", FakeOpenAI)
    client = OpenAICompatClient("k", "http://example/v1", "m", temperature=0.9, max_tokens=100)
    client.generate("sys", "usr")
    assert captured["temperature"] == 0.9
    assert captured["max_tokens"] == 100

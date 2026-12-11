import pytest

from app.ai.exceptions import AIConfigurationError
from app.ai.factory import create_image_provider, create_text_provider
from app.ai.providers.mock import MockAIProvider, MockImageProvider
from app.core.config import Settings


def make_settings(**overrides) -> Settings:
    base = {
        "anthropic_api_key": None,
    }
    base.update(overrides)
    return Settings(_env_file=None, **base)


def test_mock_provider_selected():
    provider = create_text_provider(make_settings(ai_provider="mock"))
    assert isinstance(provider, MockAIProvider)


def test_missing_credentials_raise_configuration_error():
    with pytest.raises(AIConfigurationError):
        create_text_provider(make_settings(ai_provider="claude"))


def test_local_providers_are_the_default(monkeypatch):
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    monkeypatch.delenv("AI_IMAGE_PROVIDER", raising=False)
    from app.ai.providers.comfyui.provider import ComfyUIImageProvider
    from app.ai.providers.ollama.provider import OllamaProvider

    settings = Settings(_env_file=None)
    assert settings.ai_provider == "ollama"
    assert settings.ai_image_provider == "comfyui"
    assert isinstance(create_text_provider(settings), OllamaProvider)
    assert isinstance(create_image_provider(settings), ComfyUIImageProvider)


@pytest.mark.parametrize("name", ["openai", "gemini"])
def test_paid_providers_are_removed(name):
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        make_settings(ai_provider=name)
    with pytest.raises(ValidationError):
        make_settings(ai_image_provider=name)


def test_bedrock_is_not_implemented_yet():
    with pytest.raises(AIConfigurationError):
        create_text_provider(make_settings(ai_provider="bedrock"))


def test_claude_provider_builds_with_key():
    from app.ai.providers.claude import ClaudeProvider

    provider = create_text_provider(
        make_settings(ai_provider="claude", anthropic_api_key="test-placeholder")
    )
    assert isinstance(provider, ClaudeProvider)


def test_configuration_error_does_not_leak_provider_name():
    with pytest.raises(AIConfigurationError) as info:
        create_text_provider(make_settings(ai_provider="claude"))

    message = info.value.message.lower()
    for vendor in ("claude", "anthropic", "openai", "gemini", "bedrock", "ollama", "comfy"):
        assert vendor not in message


def test_mock_image_provider_selected():
    provider = create_image_provider(make_settings(ai_image_provider="mock"))
    assert isinstance(provider, MockImageProvider)


def test_blank_env_values_keep_defaults():
    settings = make_settings(ollama_model="", claude_model="  ", ai_model="", ollama_think="")
    assert settings.ollama_model == "qwen3:8b"
    assert settings.ollama_think is None
    assert settings.claude_model == "claude-opus-5-5"
    assert settings.ai_model is None

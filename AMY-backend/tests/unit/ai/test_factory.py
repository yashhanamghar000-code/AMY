import pytest

from app.ai.exceptions import AIConfigurationError
from app.ai.factory import create_image_provider, create_text_provider
from app.ai.providers.mock import MockAIProvider, MockImageProvider
from app.core.config import Settings


def make_settings(**overrides) -> Settings:
    base = {
        "anthropic_api_key": None,
        "openai_api_key": None,
        "gemini_api_key": None,
        "gemini_model": None,
    }
    base.update(overrides)
    return Settings(_env_file=None, **base)


def test_mock_provider_selected():
    provider = create_text_provider(make_settings(ai_provider="mock"))
    assert isinstance(provider, MockAIProvider)


@pytest.mark.parametrize("name", ["claude", "openai", "gemini"])
def test_missing_credentials_raise_configuration_error(name):
    with pytest.raises(AIConfigurationError):
        create_text_provider(make_settings(ai_provider=name))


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
    for vendor in ("claude", "anthropic", "openai", "gemini", "bedrock"):
        assert vendor not in message


def test_mock_image_provider_selected():
    provider = create_image_provider(make_settings(ai_image_provider="mock"))
    assert isinstance(provider, MockImageProvider)


def test_blank_env_values_keep_defaults():
    settings = make_settings(openai_model="", claude_model="  ", ai_model="")
    assert settings.openai_model == "gpt-5.6"
    assert settings.claude_model == "claude-opus-5-5"
    assert settings.ai_model is None

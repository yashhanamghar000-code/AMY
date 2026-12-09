"""
Builds providers from configuration (``AI_PROVIDER`` / ``AI_IMAGE_PROVIDER``).

Adding a provider = implement ``AIProvider`` + register a builder here.
No other module needs to change (Open/Closed principle).
"""

from collections.abc import Callable

from app.ai.exceptions import AIConfigurationError
from app.ai.interfaces import AIProvider, ImageProvider
from app.core.config import Settings


def _claude(settings: Settings) -> AIProvider:
    from app.ai.providers.claude import ClaudeProvider

    return ClaudeProvider(settings)


def _openai(settings: Settings) -> AIProvider:
    from app.ai.providers.openai.client import OpenAIProvider

    return OpenAIProvider(settings)


def _gemini(settings: Settings) -> AIProvider:
    from app.ai.providers.gemini import GeminiProvider

    return GeminiProvider(settings)


def _bedrock(settings: Settings) -> AIProvider:
    from app.ai.providers.bedrock import BedrockProvider

    return BedrockProvider(settings)


def _mock(settings: Settings) -> AIProvider:
    from app.ai.providers.mock import MockAIProvider

    return MockAIProvider()


TEXT_PROVIDERS: dict[str, Callable[[Settings], AIProvider]] = {
    "claude": _claude,
    "openai": _openai,
    "gemini": _gemini,
    "bedrock": _bedrock,
    "mock": _mock,
}


def _mock_image(settings: Settings) -> ImageProvider:
    from app.ai.providers.mock import MockImageProvider

    return MockImageProvider()


def _openai_image(settings: Settings) -> ImageProvider:
    from app.ai.providers.openai.image import OpenAIImageProvider

    return OpenAIImageProvider(settings)


IMAGE_PROVIDERS: dict[str, Callable[[Settings], ImageProvider]] = {
    "mock": _mock_image,
    "openai": _openai_image,
}


def create_text_provider(settings: Settings) -> AIProvider:
    builder = TEXT_PROVIDERS.get(settings.ai_provider)
    if builder is None:
        raise AIConfigurationError()
    return builder(settings)


def create_image_provider(settings: Settings) -> ImageProvider:
    builder = IMAGE_PROVIDERS.get(settings.ai_image_provider)
    if builder is None:
        raise AIConfigurationError("The image service is not configured.")
    return builder(settings)

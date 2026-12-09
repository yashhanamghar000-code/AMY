"""
AWS Bedrock provider - PLANNED, NOT IMPLEMENTED.

Goal: serve AMY from a model hosted in Amazon Bedrock (e.g. a small
language model or Claude on Bedrock) without changing any agent code.

Implementation notes for the future:
* implement ``generate_text`` / ``generate_json`` from ``AIProvider``
* read ``BEDROCK_REGION`` / ``BEDROCK_MODEL_ID`` from settings
* authenticate with the standard AWS credential chain (IAM role in
  deployment); never with keys in code or images
* for Claude on Bedrock prefer the ``AnthropicBedrockMantle`` client of
  the ``anthropic`` SDK, so ``ClaudeProvider`` logic can be reused
* add contract tests in ``tests/unit/ai`` before enabling it
"""

from app.ai.exceptions import AIConfigurationError
from app.ai.interfaces import AIJSONRequest, AIProvider, AIRequest, AIResponse
from app.core.config import Settings


class BedrockProvider(AIProvider):
    name = "bedrock"

    def __init__(self, settings: Settings) -> None:
        raise AIConfigurationError(
            "This AI backend is planned but not available yet."
        )

    async def generate_text(self, request: AIRequest) -> AIResponse:
        raise NotImplementedError

    async def generate_json(self, request: AIJSONRequest) -> AIResponse:
        raise NotImplementedError

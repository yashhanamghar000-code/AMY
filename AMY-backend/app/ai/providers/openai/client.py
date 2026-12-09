"""
OpenAI provider (Responses API).

Kept from the original implementation and adapted to the provider-neutral
``AIProvider`` contract. Prompts and credentials are never logged.
"""

import json
import logging
from typing import Any

from app.ai.exceptions import (
    AIConfigurationError,
    AIProviderError,
    AIRateLimitError,
    AIResponseError,
    AITimeoutError,
)
from app.ai.interfaces import (
    AIJSONRequest,
    AIProvider,
    AIRequest,
    AIResponse,
)
from app.core.config import Settings

logger = logging.getLogger(__name__)


class OpenAIProvider(AIProvider):
    name = "openai"
    supports_web_search = True

    def __init__(self, settings: Settings) -> None:
        if not settings.openai_api_key:
            raise AIConfigurationError()

        import openai

        self._openai = openai
        self.settings = settings
        self.client = openai.AsyncOpenAI(
            api_key=settings.openai_api_key,
            timeout=settings.ai_timeout_seconds,
            max_retries=settings.ai_max_retries,
        )

    def _model(self, request: AIRequest) -> str:
        return request.model or self.settings.ai_model or self.settings.openai_model

    async def _create(self, **params: Any):
        openai = self._openai

        try:
            return await self.client.responses.create(**params)
        except openai.APITimeoutError as exc:
            raise AITimeoutError() from exc
        except openai.RateLimitError as exc:
            raise AIRateLimitError() from exc
        except openai.AuthenticationError as exc:
            logger.error("AI provider rejected the configured credentials.")
            raise AIConfigurationError() from exc
        except openai.APIError as exc:
            logger.error("AI provider request failed (%s).", type(exc).__name__)
            raise AIProviderError() from exc

    async def generate_text(self, request: AIRequest) -> AIResponse:
        tools = [{"type": "web_search"}] if request.use_web_search else None

        response = await self._create(
            model=self._model(request),
            instructions=request.instructions,
            input=request.input_text,
            tools=tools,
        )

        return AIResponse(
            text=response.output_text,
            response_id=response.id,
            model=getattr(response, "model", None),
        )

    async def generate_json(self, request: AIJSONRequest) -> AIResponse:
        tools = [{"type": "web_search"}] if request.use_web_search else None

        response = await self._create(
            model=self._model(request),
            instructions=request.instructions,
            input=request.input_text,
            tools=tools,
            text={
                "format": {
                    "type": "json_schema",
                    "name": request.schema_name,
                    "schema": request.schema,
                    "strict": True,
                }
            },
        )

        try:
            data = json.loads(response.output_text)
        except json.JSONDecodeError as exc:
            raise AIResponseError() from exc

        return AIResponse(
            text=response.output_text,
            data=data,
            response_id=response.id,
            model=getattr(response, "model", None),
        )

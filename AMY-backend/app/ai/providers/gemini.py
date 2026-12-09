"""
Gemini (Google) provider using the ``google-genai`` SDK.

Optional: install ``requirements/gemini.txt``. Status: implemented against
the SDK's documented types, not yet verified against the live API.
"""

import json
import logging

from app.ai.exceptions import (
    AIConfigurationError,
    AIProviderError,
    AIResponseError,
)
from app.ai.interfaces import (
    AIJSONRequest,
    AIProvider,
    AIRequest,
    AIResponse,
)
from app.core.config import Settings

logger = logging.getLogger(__name__)


class GeminiProvider(AIProvider):
    name = "gemini"
    supports_web_search = True

    def __init__(self, settings: Settings) -> None:
        if not settings.gemini_api_key or not settings.gemini_model:
            raise AIConfigurationError()

        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:
            raise AIConfigurationError() from exc

        self.settings = settings
        self.types = types
        self.client = genai.Client(api_key=settings.gemini_api_key)

    def _model(self, request: AIRequest) -> str:
        return request.model or self.settings.ai_model or self.settings.gemini_model

    async def _generate(self, request: AIRequest, **config_kwargs):
        types = self.types

        tools = None
        if request.use_web_search:
            tools = [types.Tool(google_search=types.GoogleSearch())]

        config = types.GenerateContentConfig(
            system_instruction=request.instructions,
            max_output_tokens=(
                request.max_output_tokens or self.settings.ai_max_output_tokens
            ),
            tools=tools,
            **config_kwargs,
        )

        try:
            return await self.client.aio.models.generate_content(
                model=self._model(request),
                contents=request.input_text,
                config=config,
            )
        except Exception as exc:
            logger.error("AI provider request failed (%s).", type(exc).__name__)
            raise AIProviderError() from exc

    async def generate_text(self, request: AIRequest) -> AIResponse:
        response = await self._generate(request)
        return AIResponse(text=response.text or "", model=self._model(request))

    async def generate_json(self, request: AIJSONRequest) -> AIResponse:
        response = await self._generate(
            request,
            response_mime_type="application/json",
            response_json_schema=request.schema,
        )

        try:
            data = json.loads(response.text or "")
        except json.JSONDecodeError as exc:
            raise AIResponseError() from exc

        return AIResponse(
            text=response.text or "",
            data=data,
            model=self._model(request),
        )

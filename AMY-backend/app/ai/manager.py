"""
AIManager - the single entry point business code uses for AI.

Responsibilities:
* lazily build the configured provider (via ``factory``)
* enforce an overall timeout per call
* retry transient failures (timeouts / rate limits) with backoff
* return the normalized ``AIResponse``
* log metadata only (never prompts, outputs or credentials)
"""

import asyncio
import logging
import time
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.ai.exceptions import TRANSIENT_ERRORS, AITimeoutError
from app.ai.factory import create_image_provider, create_text_provider
from app.ai.interfaces import (
    AIJSONRequest,
    AIProvider,
    AIRequest,
    AIResponse,
    ImageOptions,
    ImageProvider,
    ImageResult,
)
from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

# Indirection so tests can skip the backoff delay.
_backoff = asyncio.sleep


class AIManager:
    def __init__(
        self,
        settings: Settings,
        provider: AIProvider | None = None,
        image_provider: ImageProvider | None = None,
    ) -> None:
        self.settings = settings
        self._provider = provider
        self._image_provider = image_provider

    # -----------------------------------------------------------------
    # providers (built on first use so a missing key only matters when
    # the feature is actually used)
    # -----------------------------------------------------------------

    @property
    def provider(self) -> AIProvider:
        if self._provider is None:
            self._provider = create_text_provider(self.settings)
        return self._provider

    @property
    def image_provider(self) -> ImageProvider:
        if self._image_provider is None:
            self._image_provider = create_image_provider(self.settings)
        return self._image_provider

    # -----------------------------------------------------------------
    # public API
    # -----------------------------------------------------------------

    async def generate_text(
        self,
        *,
        instructions: str,
        input_text: str,
        use_web_search: bool = False,
        model: str | None = None,
    ) -> AIResponse:
        request = AIRequest(
            instructions=instructions,
            input_text=input_text,
            use_web_search=use_web_search,
            model=model,
        )
        return await self._call("text", self.provider.generate_text, request)

    async def generate_json(
        self,
        *,
        instructions: str,
        input_text: str,
        schema_name: str,
        schema: dict[str, Any],
        use_web_search: bool = False,
        model: str | None = None,
    ) -> AIResponse:
        request = AIJSONRequest(
            instructions=instructions,
            input_text=input_text,
            use_web_search=use_web_search,
            model=model,
            schema_name=schema_name,
            schema=schema,
        )
        return await self._call("json", self.provider.generate_json, request)

    async def generate_image(
        self,
        *,
        prompt: str,
        output_path: Path,
        options: ImageOptions | None = None,
    ) -> ImageResult:
        started = time.perf_counter()
        result = await self._with_timeout(
            self.image_provider.generate_image(prompt, output_path, options),
            budget=self.settings.comfyui_timeout_seconds * 2 + 30,
        )
        logger.info("AI image call ok in %d ms.", (time.perf_counter() - started) * 1000)
        return result

    # -----------------------------------------------------------------
    # internals
    # -----------------------------------------------------------------

    async def _with_timeout(self, awaitable, budget: float | None = None):
        # Provider SDKs have their own per-request timeout and retries; this
        # is the outer wall-clock guard for one logical call. Local models
        # can wait for the GPU, so the JSON repair round-trip is included.
        if budget is None:
            budget = self.settings.ai_timeout_seconds * (
                self.settings.ai_max_retries + 1 + self.settings.ollama_json_repairs
            )
        try:
            return await asyncio.wait_for(awaitable, timeout=budget)
        except asyncio.TimeoutError as exc:
            raise AITimeoutError() from exc

    async def _call(self, kind: str, func, request: AIRequest) -> AIResponse:
        attempts = 2  # provider SDKs already retry; one extra manager retry
        for attempt in range(1, attempts + 1):
            started = time.perf_counter()
            try:
                response = await self._with_timeout(func(request))
            except TRANSIENT_ERRORS as exc:
                logger.warning(
                    "AI %s call failed transiently (%s), attempt %s/%s.",
                    kind,
                    type(exc).__name__,
                    attempt,
                    attempts,
                )
                if attempt == attempts:
                    raise
                await _backoff(2 ** attempt)
                continue

            logger.info(
                "AI %s call ok in %d ms (in=%s out=%s tokens).",
                kind,
                (time.perf_counter() - started) * 1000,
                response.input_tokens,
                response.output_tokens,
            )
            return response

        raise AITimeoutError()  # pragma: no cover - loop always returns/raises


@lru_cache
def get_ai_manager() -> AIManager:
    return AIManager(get_settings())

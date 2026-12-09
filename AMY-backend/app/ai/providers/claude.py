"""
Claude (Anthropic) provider - the default AMY text provider.

Uses the official ``anthropic`` Python SDK:
* structured output via ``output_config.format`` (json_schema)
* optional server-side web search tool (``web_search_20260318``)
* streaming + ``get_final_message()`` so long answers don't hit HTTP timeouts
* SDK-level retries/timeouts configured from settings
* optional server-side refusal fallback (beta ``server-side-fallback-2026-07-01``)

Prompts, responses and credentials are never logged here.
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

WEB_SEARCH_TOOL: dict[str, Any] = {
    "type": "web_search_20260318",
    "name": "web_search",
    "max_uses": 5,
}

FALLBACK_BETA = "server-side-fallback-2026-07-01"

# A server-tool turn may pause; we continue it a bounded number of times.
MAX_PAUSE_CONTINUATIONS = 3


class ClaudeProvider(AIProvider):
    name = "claude"
    supports_web_search = True

    def __init__(self, settings: Settings) -> None:
        if not settings.anthropic_api_key:
            raise AIConfigurationError()

        try:
            import anthropic
        except ImportError as exc:  # pragma: no cover - dependency missing
            raise AIConfigurationError() from exc

        self._anthropic = anthropic
        self.settings = settings
        self.client = anthropic.AsyncAnthropic(
            api_key=settings.anthropic_api_key,
            timeout=settings.ai_timeout_seconds,
            max_retries=settings.ai_max_retries,
        )

    # -----------------------------------------------------------------
    # public API
    # -----------------------------------------------------------------

    async def generate_text(self, request: AIRequest) -> AIResponse:
        message = await self._run(request, output_format=None)
        return self._to_response(message, parse_json=False)

    async def generate_json(self, request: AIJSONRequest) -> AIResponse:
        output_format = {
            "type": "json_schema",
            "schema": request.schema,
        }
        message = await self._run(request, output_format=output_format)
        return self._to_response(message, parse_json=True)

    # -----------------------------------------------------------------
    # internals
    # -----------------------------------------------------------------

    def _model(self, request: AIRequest) -> str:
        return request.model or self.settings.ai_model or self.settings.claude_model

    async def _run(
        self,
        request: AIRequest,
        *,
        output_format: dict[str, Any] | None,
    ):
        output_config: dict[str, Any] = {"effort": self.settings.claude_effort}
        if output_format is not None:
            output_config["format"] = output_format

        params: dict[str, Any] = {
            "model": self._model(request),
            "max_tokens": (
                request.max_output_tokens or self.settings.ai_max_output_tokens
            ),
            "system": request.instructions,
            "output_config": output_config,
        }
        if request.use_web_search:
            params["tools"] = [WEB_SEARCH_TOOL]

        messages: list[dict[str, Any]] = [
            {"role": "user", "content": request.input_text},
        ]

        anthropic = self._anthropic

        try:
            for _ in range(MAX_PAUSE_CONTINUATIONS + 1):
                message = await self._stream(params, messages)

                if message.stop_reason != "pause_turn":
                    return message

                # Continue a paused server-tool turn.
                messages = [
                    *messages,
                    {"role": "assistant", "content": message.content},
                ]

            raise AIResponseError()

        except anthropic.APITimeoutError as exc:
            raise AITimeoutError() from exc
        except anthropic.RateLimitError as exc:
            raise AIRateLimitError() from exc
        except anthropic.AuthenticationError as exc:
            logger.error("AI provider rejected the configured credentials.")
            raise AIConfigurationError() from exc
        except anthropic.APIStatusError as exc:
            logger.error("AI provider returned HTTP %s.", exc.status_code)
            if exc.status_code >= 500:
                raise AIProviderError() from exc
            raise AIProviderError(status_code=502) from exc
        except anthropic.APIConnectionError as exc:
            logger.error("AI provider connection failed.")
            raise AIProviderError() from exc

    async def _stream(self, params: dict[str, Any], messages: list[dict[str, Any]]):
        if self.settings.claude_refusal_fallback:
            async with self.client.beta.messages.stream(
                **params,
                messages=messages,
                betas=[FALLBACK_BETA],
                fallbacks="default",
            ) as stream:
                return await stream.get_final_message()

        async with self.client.messages.stream(
            **params,
            messages=messages,
        ) as stream:
            return await stream.get_final_message()

    def _to_response(self, message, *, parse_json: bool) -> AIResponse:
        if message.stop_reason == "refusal":
            logger.warning("AI provider declined the request.")
            raise AIResponseError("The AI service declined this request.")

        if message.stop_reason == "max_tokens":
            raise AIResponseError("The AI response was truncated.")

        text_blocks = [
            block.text
            for block in message.content
            if getattr(block, "type", None) == "text"
        ]

        # With web search the answer can be split across several text
        # blocks (citations); the structured answer is the last one.
        text = "".join(text_blocks)

        data = None
        if parse_json:
            candidate = text_blocks[-1] if text_blocks else ""
            try:
                data = json.loads(candidate)
            except json.JSONDecodeError:
                try:
                    data = json.loads(text)
                except json.JSONDecodeError as exc:
                    raise AIResponseError() from exc

        usage = getattr(message, "usage", None)

        return AIResponse(
            text=text,
            data=data,
            response_id=message.id,
            model=message.model,
            input_tokens=getattr(usage, "input_tokens", None),
            output_tokens=getattr(usage, "output_tokens", None),
        )

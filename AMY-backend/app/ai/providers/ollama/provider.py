"""
Local text provider: any chat model served by Ollama (default Qwen 3 8B).

* structured output through Ollama's JSON-schema ``format`` + validation
  + one repair round-trip when the answer does not match the schema
* runs under the GPU manager so it never shares the card with the image model
* no web access: research material is gathered by ``app.research`` and passed
  in the prompt, so ``use_web_search`` is accepted and ignored
"""

import json
import logging

from app.ai import prompt_manager
from app.ai.exceptions import AIResponseError
from app.ai.gpu_manager import get_gpu_manager
from app.ai.interfaces import AIJSONRequest, AIProvider, AIRequest, AIResponse
from app.ai.providers.ollama.ollama_client import OllamaClient
from app.core.config import Settings

logger = logging.getLogger(__name__)


class OllamaProvider(AIProvider):
    name = "ollama"
    supports_web_search = False

    def __init__(self, settings: Settings, client: OllamaClient | None = None) -> None:
        self.settings = settings
        self.client = client or OllamaClient(
            settings.ollama_base_url, timeout=settings.ai_timeout_seconds
        )

    def _model(self, request: AIRequest) -> str:
        return request.model or self.settings.ai_model or self.settings.ollama_model

    def _options(self, request: AIRequest, *, json_mode: bool) -> dict:
        options: dict = {
            "temperature": self.settings.ollama_temperature if not json_mode else min(
                self.settings.ollama_temperature, 0.3
            ),
            "num_ctx": self.settings.ollama_num_ctx,
        }
        if request.max_output_tokens:
            options["num_predict"] = request.max_output_tokens
        return options

    async def _chat(self, request: AIRequest, messages: list[dict], *, schema=None) -> dict:
        async with get_gpu_manager().use("text"):
            return await self.client.chat(
                model=self._model(request),
                messages=messages,
                format=schema,
                options=self._options(request, json_mode=schema is not None),
                keep_alive=self.settings.ollama_keep_alive,
                think=self.settings.ollama_think,
            )

    @staticmethod
    def _content(reply: dict) -> str:
        if reply.get("done_reason") == "length":
            raise AIResponseError("The content model's answer was cut off.")
        return str((reply.get("message") or {}).get("content") or "")

    @staticmethod
    def _response(reply: dict, text: str, data=None) -> AIResponse:
        return AIResponse(
            text=text,
            data=data,
            response_id=None,
            model=reply.get("model"),
            input_tokens=reply.get("prompt_eval_count"),
            output_tokens=reply.get("eval_count"),
        )

    # ------------------------------------------------------------------

    async def generate_text(self, request: AIRequest) -> AIResponse:
        messages = [
            {"role": "system", "content": prompt_manager.text_system_prompt(request.instructions)},
            {"role": "user", "content": request.input_text},
        ]
        reply = await self._chat(request, messages)
        return self._response(reply, self._content(reply))

    async def generate_json(self, request: AIJSONRequest) -> AIResponse:
        messages = [
            {
                "role": "system",
                "content": prompt_manager.json_system_prompt(request.instructions, request.schema),
            },
            {"role": "user", "content": request.input_text},
        ]

        attempts = 1 + max(0, self.settings.ollama_json_repairs)
        errors: list[str] = []
        for attempt in range(1, attempts + 1):
            reply = await self._chat(request, messages, schema=request.schema)
            text = self._content(reply)
            try:
                data = prompt_manager.extract_json(text)
            except (json.JSONDecodeError, ValueError):
                errors = ["the answer was not valid JSON"]
            else:
                errors = prompt_manager.validate(data, request.schema)
                if not errors:
                    return self._response(reply, text, data)

            logger.info(
                "Content model answer failed schema '%s' (attempt %s/%s, %s issues).",
                request.schema_name,
                attempt,
                attempts,
                len(errors),
            )
            messages = [
                *messages,
                {"role": "assistant", "content": text[:4000]},
                {"role": "user", "content": prompt_manager.repair_prompt(errors)},
            ]

        raise AIResponseError("The content model's answer did not have the expected format.")

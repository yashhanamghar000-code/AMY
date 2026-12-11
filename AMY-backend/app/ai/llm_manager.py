"""
Lifecycle and status of the local text model (Ollama).

Generation goes through ``AIManager`` / ``OllamaProvider``; this module
answers "is the content model usable?" and frees its GPU memory on request.
"""

import logging
from typing import Any

from app.ai.exceptions import AIProviderError
from app.ai.providers.ollama.ollama_client import OllamaClient
from app.core.config import Settings

logger = logging.getLogger(__name__)


def _same_model(a: str, b: str) -> bool:
    # Ollama reports "qwen3:8b"; a configured "qwen3" means "qwen3:latest".
    norm = lambda name: name if ":" in name else f"{name}:latest"  # noqa: E731
    return norm(a) == norm(b)


class LLMManager:
    def __init__(self, settings: Settings, client: OllamaClient | None = None) -> None:
        self.settings = settings
        self.client = client or OllamaClient(settings.ollama_base_url)

    @property
    def model(self) -> str:
        return self.settings.ai_model or self.settings.ollama_model

    async def status(self) -> dict[str, Any]:
        """state: ready | loaded | not_installed | not_running"""

        result: dict[str, Any] = {
            "model": self.model,
            "state": "not_running",
            "available": False,
            "loaded": False,
            "vram_mb": None,
            "hint": "Start Ollama (run `ollama serve` or open the Ollama app).",
        }
        try:
            installed = await self.client.list_models()
        except AIProviderError:
            return result

        if not any(_same_model(str(m.get("name") or m.get("model")), self.model) for m in installed):
            result.update(
                state="not_installed",
                hint=f"Install the content model: ollama pull {self.model}",
            )
            return result

        result.update(state="ready", available=True, hint=None)
        try:
            for item in await self.client.loaded_models():
                if _same_model(str(item.get("name") or item.get("model")), self.model):
                    vram = item.get("size_vram")
                    result.update(
                        state="loaded",
                        loaded=True,
                        vram_mb=int(vram) // (1024 * 1024) if vram else None,
                    )
        except AIProviderError:
            pass
        return result

    async def unload(self) -> None:
        await self.client.unload(self.model)

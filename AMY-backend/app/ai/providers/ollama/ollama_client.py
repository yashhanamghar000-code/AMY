"""
Thin async client for the Ollama HTTP API.

Only the endpoints AMY needs:

* ``POST /api/chat``      - chat completion, optional JSON-schema ``format``
* ``GET  /api/tags``      - models installed on the machine
* ``GET  /api/ps``        - models currently loaded (and their VRAM use)
* ``POST /api/generate``  - with ``keep_alive: 0`` to unload a model
* ``GET  /api/version``   - liveness

Errors are mapped to provider-neutral ``app.ai.exceptions``; nothing here
logs prompts or model output.
"""

import logging
from typing import Any

import httpx

from app.ai.exceptions import (
    AIModelUnavailableError,
    AIOutOfMemoryError,
    AIProviderError,
    AITimeoutError,
)

logger = logging.getLogger(__name__)


class OllamaError(AIProviderError):
    """Request failed. ``raw`` keeps the service's own text for internal checks;
    it is never returned to API clients."""

    def __init__(self, message: str, *, raw: str = "", status_code: int = 502) -> None:
        super().__init__(message, status_code=status_code)
        self.raw = raw


class OllamaClient:
    def __init__(
        self,
        base_url: str,
        *,
        timeout: float = 300.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._transport = transport

    def _client(self, timeout: float | None = None) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self.base_url,
            timeout=httpx.Timeout(timeout or self.timeout, connect=5.0),
            transport=self._transport,
        )

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        try:
            async with self._client(timeout) as client:
                response = await client.request(method, path, json=json)
        except httpx.TimeoutException as exc:
            raise AITimeoutError("The content model took too long to answer.") from exc
        except httpx.TransportError as exc:
            logger.warning("Content model service is not reachable.")
            raise AIModelUnavailableError(
                "The content model is not running. Start Ollama and try again."
            ) from exc

        if response.status_code >= 400:
            detail = _error_text(response)
            lowered = detail.lower()
            logger.warning("Content model service returned HTTP %s.", response.status_code)
            if response.status_code == 404 or "not found" in lowered:
                raise AIModelUnavailableError(
                    "The content model is not installed. Pull it with Ollama first."
                )
            if "out of memory" in lowered or "cuda error" in lowered:
                raise AIOutOfMemoryError(
                    "The graphics card ran out of memory while writing. Close other "
                    "GPU apps or use a smaller content model."
                )
            raise OllamaError("The content model request failed.", raw=detail)

        try:
            return response.json()
        except ValueError as exc:
            raise OllamaError("The content model returned an unreadable answer.") from exc

    # ------------------------------------------------------------------

    async def chat(
        self,
        *,
        model: str,
        messages: list[dict[str, str]],
        format: dict[str, Any] | str | None = None,
        options: dict[str, Any] | None = None,
        keep_alive: str | int | None = None,
        think: bool | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"model": model, "messages": messages, "stream": False}
        if format is not None:
            body["format"] = format
        if options:
            body["options"] = options
        if keep_alive is not None:
            body["keep_alive"] = keep_alive
        if think is not None:
            body["think"] = think
        try:
            return await self._request("POST", "/api/chat", json=body)
        except OllamaError as exc:
            # Models without a thinking mode reject the ``think`` flag.
            if think is not None and "think" in exc.raw.lower():
                body.pop("think", None)
                return await self._request("POST", "/api/chat", json=body)
            raise

    async def list_models(self) -> list[dict[str, Any]]:
        data = await self._request("GET", "/api/tags", timeout=10)
        return list(data.get("models") or [])

    async def loaded_models(self) -> list[dict[str, Any]]:
        data = await self._request("GET", "/api/ps", timeout=10)
        return list(data.get("models") or [])

    async def unload(self, model: str) -> None:
        await self._request(
            "POST", "/api/generate", json={"model": model, "keep_alive": 0}, timeout=30
        )

    async def version(self) -> str:
        data = await self._request("GET", "/api/version", timeout=5)
        return str(data.get("version") or "")


def _error_text(response: httpx.Response) -> str:
    try:
        data = response.json()
        if isinstance(data, dict) and data.get("error"):
            return str(data["error"])
    except ValueError:
        pass
    return response.text[:300]


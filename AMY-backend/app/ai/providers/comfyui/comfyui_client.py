"""
Thin async client for the ComfyUI HTTP API.

* ``POST /prompt``                 - queue a workflow (API format)
* ``GET  /history/{prompt_id}``    - poll until the run finished
* ``GET  /view``                   - download an output image
* ``POST /upload/image``           - source picture for image-to-image
* ``POST /free``                   - unload models / free VRAM
* ``GET  /system_stats``           - GPU name and VRAM
* ``GET  /object_info/<node>``     - installed checkpoints
* ``WS   /ws?clientId=``           - live sampler progress (best effort)

Nothing here logs prompts.
"""

import asyncio
import contextlib
import json
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any
from uuid import uuid4

import httpx

from app.ai.exceptions import (
    AIModelUnavailableError,
    AIOutOfMemoryError,
    AIProviderError,
    AITimeoutError,
)

logger = logging.getLogger(__name__)

OOM_MARKERS = ("out of memory", "outofmemory", "cuda error: out of memory", "allocation on device")


class ComfyUIError(AIProviderError):
    def __init__(self, message: str, *, raw: str = "") -> None:
        super().__init__(message)
        self.raw = raw


def is_oom(text: str) -> bool:
    lowered = text.lower()
    return any(marker in lowered for marker in OOM_MARKERS)


class ComfyUIClient:
    def __init__(
        self,
        base_url: str,
        *,
        timeout: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._transport = transport
        self.client_id = str(uuid4())

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self.base_url,
            timeout=httpx.Timeout(self.timeout, connect=5.0),
            transport=self._transport,
        )

    async def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        try:
            async with self._client() as client:
                return await client.request(method, path, **kwargs)
        except httpx.TimeoutException as exc:
            raise AITimeoutError("The image model did not answer in time.") from exc
        except httpx.TransportError as exc:
            logger.warning("Image model service is not reachable.")
            raise AIModelUnavailableError(
                "The image model is not running. Start ComfyUI and try again."
            ) from exc

    # ------------------------------------------------------------------

    async def queue(self, workflow: dict[str, Any]) -> str:
        response = await self._request(
            "POST", "/prompt", json={"prompt": workflow, "client_id": self.client_id}
        )
        if response.status_code >= 400:
            raw = response.text[:2000]
            logger.warning("Image model rejected the workflow (HTTP %s).", response.status_code)
            if "ckpt_name" in raw or "value_not_in_list" in raw:
                raise AIModelUnavailableError(
                    "The image model checkpoint is not installed in ComfyUI."
                )
            raise ComfyUIError("The image model rejected the request.", raw=raw)
        data = response.json()
        prompt_id = data.get("prompt_id")
        if not prompt_id:
            raise ComfyUIError("The image model did not accept the request.", raw=str(data)[:500])
        return str(prompt_id)

    async def wait(
        self, prompt_id: str, *, timeout: float, poll_seconds: float = 1.0
    ) -> dict[str, Any]:
        deadline = time.monotonic() + timeout
        while True:
            response = await self._request("GET", f"/history/{prompt_id}")
            if response.status_code == 200:
                entry = (response.json() or {}).get(prompt_id)
                if entry:
                    status = entry.get("status") or {}
                    if status.get("status_str") == "error":
                        raw = _error_message(status)
                        if is_oom(raw):
                            raise AIOutOfMemoryError()
                        raise ComfyUIError("The image model failed to create the image.", raw=raw)
                    if status.get("completed", True) and entry.get("outputs"):
                        return entry
            if time.monotonic() >= deadline:
                raise AITimeoutError("The image took too long to generate.")
            await asyncio.sleep(poll_seconds)

    def ws_url(self) -> str:
        scheme = "wss" if self.base_url.startswith("https") else "ws"
        host = self.base_url.split("://", 1)[-1]
        return f"{scheme}://{host}/ws?clientId={self.client_id}"

    async def watch_progress(
        self,
        callback: Callable[[int, int], Awaitable[None]],
        run: dict[str, str],
    ) -> None:
        """Forward ComfyUI's ``progress`` messages for one run to ``callback``.

        Start it *before* :meth:`queue` so no step is missed, then put the
        returned id into ``run["prompt_id"]``; messages of other runs are
        ignored from then on.

        Best effort: if the websocket cannot be opened (old ComfyUI, proxy,
        missing library) the image is still generated, just without steps.
        Run it as a task next to :meth:`wait` and cancel it afterwards.
        """

        try:
            from websockets.asyncio.client import connect
        except ImportError:  # pragma: no cover - library ships with uvicorn[standard]
            return
        try:
            try:
                conn = connect(self.ws_url(), open_timeout=5, max_size=2**20, proxy=None)
            except TypeError:  # websockets < 15 has no proxy option
                conn = connect(self.ws_url(), open_timeout=5, max_size=2**20)
            async with conn as ws:
                last = None
                async for raw in ws:
                    if not isinstance(raw, str):
                        continue  # binary preview frames
                    step = parse_progress(raw, run.get("prompt_id"))
                    if step and step != last:
                        last = step
                        with contextlib.suppress(Exception):
                            await callback(*step)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.debug("Image progress stream unavailable.")

    async def download(self, image: dict[str, Any]) -> bytes:
        params = {
            "filename": image.get("filename", ""),
            "subfolder": image.get("subfolder", ""),
            "type": image.get("type", "output"),
        }
        response = await self._request("GET", "/view", params=params)
        if response.status_code != 200 or not response.content:
            raise ComfyUIError("The generated image could not be downloaded.")
        return response.content

    async def upload_image(self, data: bytes, filename: str) -> str:
        """Put a source picture into ComfyUI's input folder; returns the name to load."""

        files = {"image": (filename, data, "image/png")}
        response = await self._request(
            "POST", "/upload/image", files=files, data={"overwrite": "true", "type": "input"}
        )
        if response.status_code >= 400:
            raise ComfyUIError("The source image could not be sent to the image model.")
        info = response.json() or {}
        name = str(info.get("name") or "")
        if not name:
            raise ComfyUIError("The image model did not accept the source image.")
        subfolder = str(info.get("subfolder") or "")
        return f"{subfolder}/{name}" if subfolder else name

    async def free_memory(self) -> None:
        await self._request("POST", "/free", json={"unload_models": True, "free_memory": True})

    async def system_stats(self) -> dict[str, Any]:
        response = await self._request("GET", "/system_stats")
        if response.status_code != 200:
            raise ComfyUIError("Image model status is unavailable.")
        return response.json()

    async def checkpoints(self) -> list[str]:
        response = await self._request("GET", "/object_info/CheckpointLoaderSimple")
        if response.status_code != 200:
            return []
        try:
            spec = response.json()["CheckpointLoaderSimple"]["input"]["required"]["ckpt_name"]
        except (KeyError, TypeError, ValueError):
            return []
        # Older ComfyUI: [[names...]]; newer: ["COMBO", {"options": [names...]}]
        if spec and isinstance(spec[0], list):
            return [str(name) for name in spec[0]]
        if len(spec) > 1 and isinstance(spec[1], dict):
            return [str(name) for name in spec[1].get("options", [])]
        return []


def _error_message(status: dict[str, Any]) -> str:
    for message in status.get("messages") or []:
        if isinstance(message, list) and len(message) == 2 and message[0] == "execution_error":
            details = message[1] or {}
            return f"{details.get('exception_type', '')}: {details.get('exception_message', '')}"
    return "execution error"


def parse_progress(raw: str, prompt_id: str | None) -> tuple[int, int] | None:
    """``(step, total)`` from a ComfyUI websocket message (for ``prompt_id`` if given)."""

    try:
        message = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(message, dict) or message.get("type") != "progress":
        return None
    data = message.get("data") or {}
    if prompt_id and data.get("prompt_id") not in (None, prompt_id):
        return None
    try:
        value, total = int(data["value"]), int(data["max"])
    except (KeyError, TypeError, ValueError):
        return None
    if total <= 0:
        return None
    return max(0, min(value, total)), total


def first_image(entry: dict[str, Any], output_node: str | None = None) -> dict[str, Any]:
    outputs = entry.get("outputs") or {}
    nodes = [output_node] if output_node and output_node in outputs else list(outputs)
    for node in nodes:
        images = (outputs.get(node) or {}).get("images") or []
        if images:
            return images[0]
    raise ComfyUIError("The image model returned no image.")

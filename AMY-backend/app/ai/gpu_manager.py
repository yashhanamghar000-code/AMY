"""
GPU coordination for the two local models.

An 8 GB card cannot hold the text model (~5 GB) and SDXL (~7 GB) at once,
so every GPU workload runs under ``use(kind)``:

* one workload at a time per process (an asyncio lock)
* when the kind changes (text -> image or back) the other model is told to
  release its memory first: Ollama ``keep_alive: 0``, ComfyUI ``/free``
* the last switch and errors are kept for the model-status page

Run a single job worker (or the in-process queue) on a one-GPU machine;
the lock is per process.

Releasing is best effort: if the other service is down there is nothing
to release, so failures are logged and ignored.
"""

import asyncio
import logging
import shutil
import subprocess
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache
from typing import Any, Literal

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

Workload = Literal["text", "image"]


class GPUManager:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._lock = asyncio.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self.active: Workload | None = None
        self.last: Workload | None = None
        self.last_switch_at: float | None = None
        self.waiting = 0

    def _ensure_lock(self) -> asyncio.Lock:
        # Tests and the worker may run several event loops in one process.
        loop = asyncio.get_running_loop()
        if self._loop is not loop:
            self._loop = loop
            self._lock = asyncio.Lock()
        return self._lock

    @asynccontextmanager
    async def use(self, kind: Workload) -> AsyncIterator[None]:
        lock = self._ensure_lock()
        self.waiting += 1
        try:
            await lock.acquire()
        finally:
            self.waiting -= 1
        started: float | None = None
        try:
            if self.settings.gpu_sequential_loading and self.last and self.last != kind:
                await self._release("image" if kind == "text" else "text")
                self.last_switch_at = time.time()
            self.active = kind
            started = time.monotonic()
            yield
        finally:
            self.last = kind
            self.active = None
            lock.release()
            if started is not None:
                await _record_gpu_time(kind, time.monotonic() - started)

    async def _release(self, kind: Workload) -> None:
        try:
            if kind == "text" and self.settings.ai_provider == "ollama":
                from app.ai.providers.ollama.ollama_client import OllamaClient

                model = self.settings.ai_model or self.settings.ollama_model
                await OllamaClient(self.settings.ollama_base_url).unload(model)
                logger.info("Released the content model from GPU memory.")
            elif kind == "image" and self.settings.ai_image_provider == "comfyui":
                from app.ai.providers.comfyui.comfyui_client import ComfyUIClient

                await ComfyUIClient(self.settings.comfyui_base_url).free_memory()
                logger.info("Released the image model from GPU memory.")
        except Exception as exc:  # best effort
            logger.info("GPU release for %s skipped (%s).", kind, type(exc).__name__)

    async def release_all(self) -> None:
        lock = self._ensure_lock()
        async with lock:
            await self._release("text")
            await self._release("image")
            self.last = None

    # ------------------------------------------------------------------

    def state(self) -> dict[str, Any]:
        return {
            "active": self.active,
            "last": self.last,
            "waiting": self.waiting,
            "sequential": self.settings.gpu_sequential_loading,
        }


async def _record_gpu_time(kind: Workload, seconds: float) -> None:
    """GPU time per workspace and month for the usage dashboard (best effort)."""

    from app.core.tenancy import current_workspace_id_or_none
    from app.services import usage_service

    metric = usage_service.GPU_TEXT_MS if kind == "text" else usage_service.GPU_IMAGE_MS
    await usage_service.record(current_workspace_id_or_none(), metric, int(seconds * 1000))


async def query_gpu_memory(timeout: float = 3.0) -> dict[str, Any] | None:
    """Total/used memory of the first NVIDIA GPU via ``nvidia-smi``, if present.

    Runs in a thread with ``subprocess.run``: asyncio subprocesses are not
    available on Windows' selector event loop (uvicorn --reload).
    """

    exe = shutil.which("nvidia-smi")
    if not exe:
        return None

    def run() -> str:
        result = subprocess.run(
            [exe, "--query-gpu=name,memory.total,memory.used", "--format=csv,noheader,nounits"],
            capture_output=True,
            timeout=timeout,
            check=False,
        )
        return result.stdout.decode(errors="ignore")

    try:
        out = await asyncio.to_thread(run)
    except (OSError, subprocess.SubprocessError):
        return None
    line = out.strip().splitlines()
    if not line:
        return None
    try:
        name, total, used = [part.strip() for part in line[0].split(",")]
        return {"name": name, "total_mb": int(total), "used_mb": int(used)}
    except ValueError:
        return None


@lru_cache
def get_gpu_manager() -> GPUManager:
    return GPUManager(get_settings())

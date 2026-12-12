"""
Local image provider: SDXL (default SDXL-Lightning) through ComfyUI.

* the graph comes from a workflow template (``image_workflow_manager``)
* runs under the GPU manager (the text model is unloaded first)
* sizes are snapped to multiples of 64 and scaled by ``IMAGE_RESOLUTION_SCALE``
* on CUDA out-of-memory: free VRAM and retry once at 75 % size
* every image passes ``image_quality.assess`` (noise / black / blank); a bad
  one is retried once with a new seed, then a clear error is raised
* live "step x of y" progress from ComfyUI's websocket (best effort)
"""

import asyncio
import contextlib
import logging
import random
from pathlib import Path

from app.ai.exceptions import AIBadImageError, AIOutOfMemoryError
from app.ai.gpu_manager import get_gpu_manager
from app.ai.image_quality import assess_file
from app.ai.interfaces import ImageOptions, ImageProvider, ImageResult
from app.ai.providers.comfyui.comfyui_client import ComfyUIClient, first_image
from app.ai.providers.comfyui.image_workflow_manager import ImageWorkflowManager
from app.core.config import Settings

logger = logging.getLogger(__name__)

MIN_SIDE = 512
MAX_SIDE = 1536


def snap(value: float) -> int:
    return int(max(MIN_SIDE, min(MAX_SIDE, round(value / 64) * 64)))


class ComfyUIImageProvider(ImageProvider):
    name = "comfyui"

    def __init__(
        self,
        settings: Settings,
        client: ComfyUIClient | None = None,
        workflows: ImageWorkflowManager | None = None,
    ) -> None:
        self.settings = settings
        self.client = client or ComfyUIClient(settings.comfyui_base_url)
        self.workflows = workflows or ImageWorkflowManager(settings.comfyui_workflow_dir)

    async def generate_image(
        self,
        prompt: str,
        output_path: Path,
        options: ImageOptions | None = None,
    ) -> ImageResult:
        options = options or ImageOptions()
        template = self.workflows.get(self.settings.comfyui_workflow)
        scale = self.settings.image_resolution_scale
        width, height = snap(options.width * scale), snap(options.height * scale)
        seed = options.seed if options.seed is not None else random.randint(1, 2**31 - 1)

        result = await self._generate(template, prompt, output_path, options, width, height, seed)
        if not self.settings.image_quality_check:
            return result
        report = assess_file(result.file_path)
        if report.ok:
            return result

        logger.warning(
            "Generated image failed the quality check (%s); retrying with a new seed.",
            report.reason,
        )
        seed = random.randint(1, 2**31 - 1)
        result = await self._generate(template, prompt, output_path, options, width, height, seed)
        report = assess_file(result.file_path)
        if not report.ok:
            logger.error("Generated image failed the quality check twice (%s).", report.reason)
            raise AIBadImageError()
        return result

    async def _generate(self, template, prompt, output_path, options, width, height, seed):
        try:
            return await self._run(template, prompt, output_path, options, width, height, seed)
        except AIOutOfMemoryError:
            logger.warning("Image generation ran out of GPU memory; retrying smaller.")
            await self._free()
            width, height = snap(width * 0.75), snap(height * 0.75)
            return await self._run(template, prompt, output_path, options, width, height, seed)

    async def _free(self) -> None:
        try:
            await self.client.free_memory()
        except Exception:  # best effort
            pass

    async def _run(self, template, prompt, output_path, options, width, height, seed):
        values = {
            "checkpoint": self.settings.comfyui_checkpoint,
            "positive": prompt,
            "negative": options.negative_prompt if template.uses_negative_prompt else "",
            "width": width,
            "height": height,
            "seed": seed,
            "steps": options.steps or self.settings.image_steps,
            "cfg": options.cfg if options.cfg is not None else self.settings.image_cfg,
            "filename_prefix": "AMY",
        }
        graph = template.build(values)

        async with get_gpu_manager().use("image"):
            run: dict[str, str] = {}
            watcher = (
                asyncio.create_task(self.client.watch_progress(options.progress, run))
                if options.progress
                else None
            )
            try:
                prompt_id = await self.client.queue(graph)
                run["prompt_id"] = prompt_id
                entry = await self.client.wait(
                    prompt_id, timeout=self.settings.comfyui_timeout_seconds
                )
            finally:
                if watcher:
                    watcher.cancel()
                    with contextlib.suppress(asyncio.CancelledError, Exception):
                        await watcher
            data = await self.client.download(first_image(entry, template.output_node))

        output_path = output_path.with_suffix(".png")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(data)
        return ImageResult(
            file_path=str(output_path),
            mime_type="image/png",
            width=width,
            height=height,
            seed=seed,
        )

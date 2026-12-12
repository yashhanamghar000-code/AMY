"""
Local image provider: SDXL (default SDXL-Lightning) through ComfyUI.

* the graph comes from a workflow template (``image_workflow_manager``)
* runs under the GPU manager (the text model is unloaded first)
* sizes are snapped to multiples of 64 and scaled by ``IMAGE_RESOLUTION_SCALE``
* on CUDA out-of-memory: free VRAM and retry once at 75 % size
* every image passes ``image_quality.assess`` (noise / black / blank); a bad
  one is retried once with a new seed, then a clear error is raised
* live "step x of y" progress from ComfyUI's websocket (best effort)
* ``quality="high"`` uses ``COMFYUI_QUALITY_WORKFLOW`` + its checkpoint;
  ``source_image`` runs the image-to-image template (``COMFYUI_EDIT_WORKFLOW``)
  with the sampler settings of the chosen base workflow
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
        template, base = self._templates(options)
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

    def _templates(self, options: ImageOptions):
        """(template to run, base template whose sampler settings apply)."""

        high = options.quality == "high"
        base = self.workflows.get(
            self.settings.comfyui_quality_workflow if high else self.settings.comfyui_workflow
        )
        if options.source_image:
            return self.workflows.get(self.settings.comfyui_edit_workflow), base
        return base, base

    def _checkpoint(self, options: ImageOptions) -> str:
        if options.quality == "high":
            return self.settings.comfyui_quality_checkpoint
        return self.settings.comfyui_checkpoint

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
        high = options.quality == "high"
        # The quality workflow keeps its own sampler settings (fast-model overrides would ruin it).
        steps = None if high else (options.steps or self.settings.image_steps)
        cfg = None if high else (options.cfg if options.cfg is not None else self.settings.image_cfg)
        values = {
            "checkpoint": self._checkpoint(options),
            "positive": prompt,
            "negative": options.negative_prompt if template.uses_negative_prompt else "",
            "width": width,
            "height": height,
            "seed": seed,
            "steps": steps,
            "cfg": cfg,
            "filename_prefix": "AMY",
        }
        if options.source_image:
            # Same sampler as the base workflow (Lightning: 4 steps / cfg 1 ...).
            _, base = self._templates(options)
            for key in ("steps", "cfg", "sampler_name", "scheduler"):
                if values.get(key) is None:
                    values[key] = base.default(key) or _sampler_default(base, key)
            values["denoise"] = min(0.9, max(0.2, options.denoise or 0.6))
            values["image"] = await self.client.upload_image(
                Path(options.source_image).read_bytes(), f"amy-source-{seed}.png"
            )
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


def _sampler_default(template, key: str):
    """Read sampler/scheduler from the template's KSampler when not bound."""

    for node in template.workflow.values():
        if node.get("class_type") == "KSampler":
            return node.get("inputs", {}).get(key)
    return None

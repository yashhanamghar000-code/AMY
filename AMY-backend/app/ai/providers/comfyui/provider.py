"""
Local image provider: SDXL (default SDXL-Lightning) through ComfyUI.

* the graph comes from a workflow template (``image_workflow_manager``)
* runs under the GPU manager (the text model is unloaded first)
* sizes are snapped to multiples of 64 and scaled by ``IMAGE_RESOLUTION_SCALE``
* on CUDA out-of-memory: free VRAM and retry once at 75 % size
"""

import logging
import random
from pathlib import Path

from app.ai.exceptions import AIOutOfMemoryError
from app.ai.gpu_manager import get_gpu_manager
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
            prompt_id = await self.client.queue(graph)
            entry = await self.client.wait(
                prompt_id, timeout=self.settings.comfyui_timeout_seconds
            )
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

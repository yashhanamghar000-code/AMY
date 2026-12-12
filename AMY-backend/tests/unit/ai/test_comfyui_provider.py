"""ComfyUI client/provider, workflow templates and GPU coordination (fake server)."""

import io
import json
import random

import httpx
import pytest
from PIL import Image

from app.ai.exceptions import AIBadImageError, AIModelUnavailableError
from app.ai.gpu_manager import GPUManager
from app.ai.interfaces import ImageOptions
from app.ai.providers.comfyui.comfyui_client import ComfyUIClient, parse_progress
from app.ai.providers.comfyui.image_workflow_manager import ImageWorkflowManager
from app.ai.providers.comfyui.provider import ComfyUIImageProvider, snap
from app.core.config import Settings


def png_bytes(w=64, h=64):
    """A smooth gradient: passes the image quality check."""
    image = Image.new("RGB", (w, h))
    image.putdata([(x * 4 % 256, y * 4 % 256, 128) for y in range(h) for x in range(w)])
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def noise_png_bytes(w=64, h=64):
    rng = random.Random(3)
    image = Image.new("RGB", (w, h))
    image.putdata([tuple(rng.randrange(256) for _ in range(3)) for _ in range(w * h)])
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


class FakeComfy:
    """Queue -> history -> view. ``fail_first`` makes the first run OOM."""

    def __init__(self, fail_first=None, reject=None, bad_images=0):
        self.fail_first = fail_first
        self.reject = reject
        self.bad_images = bad_images  # first N downloads are colour noise
        self.prompts: list[dict] = []
        self.freed = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/prompt":
            if self.reject:
                return httpx.Response(400, text=self.reject)
            self.prompts.append(json.loads(request.content)["prompt"])
            return httpx.Response(200, json={"prompt_id": f"p{len(self.prompts)}"})
        if path.startswith("/history/"):
            pid = path.rsplit("/", 1)[1]
            if self.fail_first and pid == "p1":
                status = {
                    "status_str": "error",
                    "messages": [
                        [
                            "execution_error",
                            {
                                "exception_type": "torch.OutOfMemoryError",
                                "exception_message": self.fail_first,
                            },
                        ]
                    ],
                }
                return httpx.Response(200, json={pid: {"status": status, "outputs": {}}})
            outputs = {"9": {"images": [{"filename": "AMY_1.png", "subfolder": "", "type": "output"}]}}
            return httpx.Response(
                200, json={pid: {"status": {"status_str": "success", "completed": True}, "outputs": outputs}}
            )
        if path == "/view":
            assert request.url.params["filename"] == "AMY_1.png"
            if self.bad_images > 0:
                self.bad_images -= 1
                return httpx.Response(200, content=noise_png_bytes())
            return httpx.Response(200, content=png_bytes())
        if path == "/upload/image":
            self.uploads = getattr(self, "uploads", 0) + 1
            return httpx.Response(200, json={"name": "amy-source.png", "subfolder": ""})
        if path == "/free":
            self.freed += 1
            return httpx.Response(200)
        if path == "/object_info/CheckpointLoaderSimple":
            spec = ["COMBO", {"options": ["sdxl_lightning_4step.safetensors"]}]
            return httpx.Response(
                200, json={"CheckpointLoaderSimple": {"input": {"required": {"ckpt_name": spec}}}}
            )
        return httpx.Response(404)


def make(fake, **settings):
    s = Settings(ai_image_provider="comfyui", mock_mode=False, **settings)
    client = ComfyUIClient(s.comfyui_base_url, transport=httpx.MockTransport(fake))
    return ComfyUIImageProvider(s, client=client)


def test_snap_sizes():
    assert snap(1080) == 1088 and snap(100) == 512 and snap(5000) == 1536


def test_workflow_templates_bind_values():
    manager = ImageWorkflowManager()
    assert {"sdxl_lightning", "sdxl_standard"} <= set(manager.available())
    graph = manager.get("sdxl_lightning").build(
        {
            "checkpoint": "x.safetensors",
            "positive": "a cat",
            "negative": "",
            "width": 896,
            "height": 1152,
            "seed": 7,
            "steps": None,
            "cfg": None,
            "filename_prefix": "AMY",
        }
    )
    assert graph["4"]["inputs"]["ckpt_name"] == "x.safetensors"
    assert graph["6"]["inputs"]["text"] == "a cat"
    assert (graph["5"]["inputs"]["width"], graph["5"]["inputs"]["height"]) == (896, 1152)
    assert graph["3"]["inputs"]["seed"] == 7
    assert graph["3"]["inputs"]["steps"] == 4 and graph["3"]["inputs"]["cfg"] == 1
    with pytest.raises(Exception):
        manager.get("../etc/passwd")


async def test_generates_png(tmp_path):
    fake = FakeComfy()
    result = await make(fake).generate_image(
        "a lighthouse", tmp_path / "bg", ImageOptions(width=1024, height=1024, seed=42)
    )
    assert result.file_path.endswith(".png")
    assert (tmp_path / "bg.png").read_bytes().startswith(b"\x89PNG")
    assert (result.width, result.height, result.seed) == (1024, 1024, 42)
    assert fake.prompts[0]["3"]["inputs"]["seed"] == 42


async def test_out_of_memory_retries_smaller(tmp_path):
    fake = FakeComfy(fail_first="Allocation on device: CUDA out of memory")
    result = await make(fake).generate_image("x", tmp_path / "bg", ImageOptions(width=1024, height=1024))
    assert fake.freed >= 1
    assert (result.width, result.height) == (768, 768)
    assert fake.prompts[1]["5"]["inputs"]["width"] == 768


async def test_missing_checkpoint_is_reported(tmp_path):
    fake = FakeComfy(reject='{"error": "value_not_in_list", "ckpt_name": "x"}')
    with pytest.raises(AIModelUnavailableError):
        await make(fake).generate_image("x", tmp_path / "bg")


async def test_checkpoint_listing():
    client = ComfyUIClient("http://comfy", transport=httpx.MockTransport(FakeComfy()))
    assert await client.checkpoints() == ["sdxl_lightning_4step.safetensors"]


async def test_gpu_manager_releases_other_model_on_switch(monkeypatch):
    manager = GPUManager(Settings(gpu_sequential_loading=True))
    released = []

    async def fake_release(kind):
        released.append(kind)

    monkeypatch.setattr(manager, "_release", fake_release)
    async with manager.use("text"):
        assert manager.state()["active"] == "text"
    async with manager.use("text"):
        pass
    async with manager.use("image"):
        pass
    async with manager.use("text"):
        pass
    assert released == ["text", "image"]
    assert manager.state()["active"] is None


async def test_noise_image_is_retried_with_a_new_seed(tmp_path):
    fake = FakeComfy(bad_images=1)
    result = await make(fake).generate_image("x", tmp_path / "bg", ImageOptions(seed=42))
    assert len(fake.prompts) == 2
    assert fake.prompts[1]["3"]["inputs"]["seed"] != 42
    assert result.seed == fake.prompts[1]["3"]["inputs"]["seed"]


async def test_noise_twice_raises_a_clear_error(tmp_path):
    fake = FakeComfy(bad_images=2)
    with pytest.raises(AIBadImageError) as info:
        await make(fake).generate_image("x", tmp_path / "bg")
    assert "GPU driver" in info.value.message
    assert len(fake.prompts) == 2


async def test_quality_check_can_be_switched_off(tmp_path):
    fake = FakeComfy(bad_images=2)
    await make(fake, image_quality_check=False).generate_image("x", tmp_path / "bg")
    assert len(fake.prompts) == 1


async def test_progress_callback_is_optional_and_best_effort(tmp_path):
    # No websocket server in the fake: the image must still be produced.
    steps = []

    async def progress(step, total):
        steps.append((step, total))

    result = await make(FakeComfy()).generate_image(
        "x", tmp_path / "bg", ImageOptions(progress=progress)
    )
    assert result.file_path.endswith(".png")


def test_parse_progress_messages():
    msg = json.dumps({"type": "progress", "data": {"value": 2, "max": 4, "prompt_id": "p1"}})
    assert parse_progress(msg, "p1") == (2, 4)
    assert parse_progress(msg, None) == (2, 4)
    assert parse_progress(msg, "other") is None
    assert parse_progress(json.dumps({"type": "status", "data": {}}), "p1") is None
    assert parse_progress("not json", "p1") is None
    assert parse_progress(json.dumps({"type": "progress", "data": {"value": 1, "max": 0}}), None) is None


async def test_high_quality_uses_the_quality_workflow_and_checkpoint(tmp_path):
    fake = FakeComfy()
    provider = make(fake, comfyui_quality_checkpoint="quality.safetensors")
    await provider.generate_image(
        "a lighthouse", tmp_path / "bg", ImageOptions(width=1024, height=1024, quality="high", steps=2, cfg=9)
    )
    graph = fake.prompts[0]
    assert graph["4"]["inputs"]["ckpt_name"] == "quality.safetensors"
    sampler = graph["3"]["inputs"]
    assert sampler["steps"] > 4 and sampler["cfg"] > 1  # the quality template's own settings


async def test_image_to_image_uploads_the_source_and_sets_denoise(tmp_path):
    fake = FakeComfy()
    source = tmp_path / "source.png"
    source.write_bytes(png_bytes())
    await make(fake).generate_image(
        "evening scene", tmp_path / "bg",
        ImageOptions(width=1024, height=1024, source_image=source, denoise=0.45),
    )
    assert fake.uploads == 1
    graph = fake.prompts[0]
    loaders = [n for n in graph.values() if n["class_type"] == "LoadImage"]
    assert loaders and loaders[0]["inputs"]["image"] == "amy-source.png"
    samplers = [n for n in graph.values() if n["class_type"] == "KSampler"]
    assert samplers[0]["inputs"]["denoise"] == 0.45
    assert samplers[0]["inputs"]["steps"] == 4  # copied from the fast workflow


def test_img2img_workflow_is_available():
    assert "sdxl_img2img" in ImageWorkflowManager().available()

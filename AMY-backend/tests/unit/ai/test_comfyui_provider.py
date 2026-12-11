"""ComfyUI client/provider, workflow templates and GPU coordination (fake server)."""

import io
import json

import httpx
import pytest
from PIL import Image

from app.ai.exceptions import AIModelUnavailableError
from app.ai.gpu_manager import GPUManager
from app.ai.interfaces import ImageOptions
from app.ai.providers.comfyui.comfyui_client import ComfyUIClient
from app.ai.providers.comfyui.image_workflow_manager import ImageWorkflowManager
from app.ai.providers.comfyui.provider import ComfyUIImageProvider, snap
from app.core.config import Settings


def png_bytes(w=8, h=8):
    out = io.BytesIO()
    Image.new("RGB", (w, h), "red").save(out, "PNG")
    return out.getvalue()


class FakeComfy:
    """Queue -> history -> view. ``fail_first`` makes the first run OOM."""

    def __init__(self, fail_first=None, reject=None):
        self.fail_first = fail_first
        self.reject = reject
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
            return httpx.Response(200, content=png_bytes())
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

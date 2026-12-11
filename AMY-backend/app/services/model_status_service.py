"""
Status of AMY's AI models for the Models panel.

What is returned depends on the caller:
* everyone: availability, state, a recovery hint, whether a job is running
* admins (``manage_models``): also the model names and GPU memory

Never returned: service URLs, ports, file paths, keys.
"""

from typing import Any

from app.ai.exceptions import AIProviderError
from app.ai.gpu_manager import get_gpu_manager, query_gpu_memory
from app.core.config import Settings, get_settings

STATE_LABELS = {
    "mock": "Demo mode",
    "ready": "Ready",
    "loaded": "Loaded on GPU",
    "not_installed": "Model not installed",
    "not_running": "Not running",
    "hosted": "Hosted service",
    "not_configured": "Not configured",
}


async def text_model_status(settings: Settings) -> dict[str, Any]:
    if settings.mock_mode or settings.ai_provider == "mock":
        return {"state": "mock", "available": True, "model": "demo", "hint": None}
    if settings.ai_provider == "ollama":
        from app.ai.llm_manager import LLMManager

        return await LLMManager(settings).status()
    if settings.ai_configured:
        return {"state": "hosted", "available": True, "model": "hosted", "hint": None}
    return {
        "state": "not_configured",
        "available": False,
        "model": None,
        "hint": "Set the text model in the backend configuration.",
    }


async def image_model_status(settings: Settings) -> dict[str, Any]:
    if settings.mock_mode or settings.ai_image_provider == "mock":
        return {"state": "mock", "available": True, "model": "demo", "hint": None}

    from app.ai.providers.comfyui.comfyui_client import ComfyUIClient

    client = ComfyUIClient(settings.comfyui_base_url, timeout=10)
    result: dict[str, Any] = {
        "state": "not_running",
        "available": False,
        "model": settings.comfyui_checkpoint,
        "workflow": settings.comfyui_workflow,
        "vram_total_mb": None,
        "vram_free_mb": None,
        "hint": "Start ComfyUI (python main.py --listen 127.0.0.1 --port 8188).",
    }
    try:
        stats = await client.system_stats()
    except AIProviderError:
        return result

    devices = stats.get("devices") or []
    if devices:
        device = devices[0]
        total, free = device.get("vram_total"), device.get("vram_free")
        result["vram_total_mb"] = int(total) // (1024 * 1024) if total else None
        result["vram_free_mb"] = int(free) // (1024 * 1024) if free else None

    try:
        checkpoints = await client.checkpoints()
    except AIProviderError:
        checkpoints = []
    if settings.comfyui_checkpoint not in checkpoints:
        result.update(
            state="not_installed",
            hint=(
                f"Put {settings.comfyui_checkpoint} in ComfyUI/models/checkpoints "
                "and restart ComfyUI."
            ),
        )
        return result

    result.update(state="ready", available=True, hint=None)
    return result


async def models_status(*, detailed: bool) -> dict[str, Any]:
    settings = get_settings()
    text = await text_model_status(settings)
    image = await image_model_status(settings)
    gpu_state = get_gpu_manager().state()

    def public(item: dict[str, Any], label: str) -> dict[str, Any]:
        out = {
            "label": label,
            "state": item["state"],
            "state_label": STATE_LABELS.get(item["state"], item["state"]),
            "available": item["available"],
            # Setup hints name tools and models: admins only.
            "hint": item.get("hint") if detailed else (
                None if item["available"] else "Ask a workspace admin to check the AI models."
            ),
        }
        if detailed:
            out["model"] = item.get("model")
            for key in ("loaded", "vram_mb", "workflow", "vram_total_mb", "vram_free_mb"):
                if key in item:
                    out[key] = item[key]
        return out

    data: dict[str, Any] = {
        "mock_mode": settings.mock_mode,
        "content_model": public(text, "Content model"),
        "image_model": public(image, "Image model"),
        "generation": {
            "busy": gpu_state["active"] is not None,
            "running": gpu_state["active"],
            "queued": gpu_state["waiting"],
        },
    }
    if detailed:
        data["gpu"] = await query_gpu_memory()
        data["generation"]["sequential_loading"] = gpu_state["sequential"]
        data["generation"]["last_model_on_gpu"] = gpu_state["last"]
    return data

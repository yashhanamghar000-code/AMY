"""AI model status (content + image model, GPU) for the Models panel."""

from fastapi import APIRouter, Depends

from app.ai.gpu_manager import get_gpu_manager
from app.api.dependencies import WorkspaceContext, require
from app.auth import roles
from app.services import audit_service
from app.services.model_status_service import models_status

router = APIRouter(prefix="/models", tags=["Models"])


@router.get("/status")
async def status(ctx: WorkspaceContext = Depends(require("read"))):
    detailed = roles.can(ctx.role, "manage_models")
    return {"success": True, "data": await models_status(detailed=detailed)}


@router.post("/release")
async def release(ctx: WorkspaceContext = Depends(require("manage_models"))):
    """Free GPU memory held by both models (e.g. before gaming / other GPU apps)."""

    await get_gpu_manager().release_all()
    await audit_service.record("models.released")
    return {"success": True, "data": await models_status(detailed=True)}

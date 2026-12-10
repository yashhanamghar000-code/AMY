from fastapi import APIRouter, Depends

from app.api.dependencies import WorkspaceContext, require
from app.core.config import get_settings

router = APIRouter(prefix="/settings", tags=["Settings"])


@router.get("")
async def settings(ctx: WorkspaceContext = Depends(require("read"))):
    config = get_settings()
    return {
        "success": True,
        "data": {
            "app_name": config.app_name,
            "app_env": config.app_env,
            "mock_mode": config.mock_mode,
            "timezone": config.timezone,
            "billing_enabled": config.billing_enabled,
            "google_login_enabled": config.google_login_enabled,
        },
    }

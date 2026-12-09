from fastapi import APIRouter

from app.core.config import get_settings


router = APIRouter(
    prefix="/health",
    tags=["Health"],
)


@router.get("")
async def health():

    settings = get_settings()

    return {
        "success": True,
        "data": {
            "status": "healthy",
            "services": {
                "database": "disabled_for_now",
                # Provider identity is intentionally not exposed.
                "ai": (
                    "mock"
                    if settings.mock_mode
                    else (
                        "configured"
                        if settings.ai_configured
                        else "not_configured"
                    )
                ),
                "linkedin": "disabled_for_now",
                "voice": "disabled_for_now",
                "scheduler": "disabled_for_now",
            },
            "storage": "in_memory",
            "mock_mode": settings.mock_mode,
        },
    }
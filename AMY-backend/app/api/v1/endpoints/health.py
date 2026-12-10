from fastapi import APIRouter
from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import session_scope

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("")
async def health():
    settings = get_settings()

    try:
        async with session_scope() as session:
            await session.execute(text("SELECT 1"))
        database = "ok"
    except Exception:
        database = "error"

    queue = "inprocess"
    if settings.queue_backend == "redis":
        try:
            from app.core.redis import get_redis

            await get_redis().ping()
            queue = "ok"
        except Exception:
            queue = "error"

    healthy = database == "ok" and queue != "error"
    return {
        "success": True,
        "data": {
            "status": "healthy" if healthy else "degraded",
            "services": {
                "database": database,
                "queue": queue,
                # Provider identity is intentionally not exposed.
                "ai": (
                    "mock"
                    if settings.mock_mode
                    else ("configured" if settings.ai_configured else "not_configured")
                ),
                "scheduler": "on",
            },
            "storage": "database",
            "mock_mode": settings.mock_mode,
        },
    }

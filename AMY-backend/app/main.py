import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import events
from app.agents.agent_registry import AGENT_DEFINITIONS
from app.api.v1.router import api_router
from app.api.websocket import router as websocket_router
from app.core import metrics
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.security import ClientHeaderMiddleware
from app.db.session import create_all, dispose_engine
from app.middleware import (
    AMYException,
    amy_exception_handler,
    configure_cors,
    unhandled_exception_handler,
)

API_VERSION = "0.3.0"

settings_config = get_settings()

configure_logging(settings_config.log_level)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.validate_for_runtime()

    if settings.db_auto_create:
        await create_all()

    events.start_relay()

    scheduler_task = None
    if settings.queue_backend == "inprocess":
        # Single-instance mode: the API also publishes scheduled posts.
        from app.scheduler.service import scheduler_loop

        scheduler_task = asyncio.create_task(scheduler_loop())

    logger.info(
        "AMY started (env=%s, mock=%s, queue=%s).",
        settings.app_env,
        settings.mock_mode,
        settings.queue_backend,
    )
    logger.info("Registered agents: %s", len(AGENT_DEFINITIONS))

    yield

    if scheduler_task is not None:
        scheduler_task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await scheduler_task
    await events.stop_relay()
    if settings.redis_url:
        from app.core.redis import close_redis

        await close_redis()
    await dispose_engine()


app = FastAPI(
    title="AMY API",
    description="AMY - AI marketing operator for LinkedIn. Multi-company (workspace) API.",
    version=API_VERSION,
    lifespan=lifespan,
)


# Order: the last added middleware runs first. CORS must wrap the
# client-header check so pre-flight requests get CORS headers.
app.add_middleware(ClientHeaderMiddleware)
configure_cors(app)

if settings_config.metrics_enabled:
    metrics.install(app)

app.add_exception_handler(AMYException, amy_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)


# Versioned API (use this from new clients).
app.include_router(api_router, prefix="/api/v1")

# Legacy un-versioned alias kept so existing scripts keep working.
# Hidden from the OpenAPI schema; remove once no client uses it.
app.include_router(api_router, prefix="/api", include_in_schema=False)

app.include_router(websocket_router)


@app.get("/")
async def root():
    return {
        "success": True,
        "data": {
            "application": "AMY",
            "status": "online",
            "version": API_VERSION,
            "api": "/api/v1",
            "storage": "database",
            "docs": "/docs",
        },
    }

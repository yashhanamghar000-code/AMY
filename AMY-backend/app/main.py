import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.agents.agent_registry import AGENT_DEFINITIONS
from app.api.v1.router import api_router
from app.api.websocket import router as websocket_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.security import ClientHeaderMiddleware
from app.middleware import (
    AMYException,
    amy_exception_handler,
    configure_cors,
    unhandled_exception_handler,
)
from app.services.agent_initializer import initialize_agents

API_VERSION = "0.2.0"

settings_config = get_settings()

configure_logging(
    settings_config.log_level
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_agents()

    logger.info("CTons AMY started.")
    logger.info("Mock mode: %s", settings_config.mock_mode)
    logger.info("Registered agents: %s", len(AGENT_DEFINITIONS))

    yield


app = FastAPI(
    title="CTons AMY API",
    description=(
        "CTons AMY local AI "
        "LinkedIn operating system."
    ),
    version=API_VERSION,
    lifespan=lifespan,
)


# Order: the last added middleware runs first. CORS must wrap the
# client-header check so pre-flight requests get CORS headers.
app.add_middleware(ClientHeaderMiddleware)
configure_cors(app)

app.add_exception_handler(
    AMYException,
    amy_exception_handler,
)

app.add_exception_handler(
    Exception,
    unhandled_exception_handler,
)


# Versioned API (use this from new clients).
app.include_router(
    api_router,
    prefix="/api/v1",
)

# Legacy un-versioned alias kept so existing scripts keep working.
# Hidden from the OpenAPI schema; remove once no client uses it.
app.include_router(
    api_router,
    prefix="/api",
    include_in_schema=False,
)

app.include_router(
    websocket_router
)


@app.get("/")
async def root():

    return {
        "success": True,
        "data": {
            "application": "CTons AMY",
            "status": "online",
            "version": API_VERSION,
            "api": "/api/v1",
            "storage": "in_memory",
            "docs": "/docs",
        },
    }

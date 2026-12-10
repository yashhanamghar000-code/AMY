"""
Live events for the UI.

``publish(event)`` sends an event to every browser connected to the
current workspace. With QUEUE_BACKEND=redis events go through Redis
pub/sub so that a job running in a worker reaches users connected to
any API instance; otherwise they are delivered in-process.
"""

import asyncio
import json
import logging
from typing import Any

from app.core.config import get_settings
from app.core.tenancy import current_workspace_id_or_none

logger = logging.getLogger(__name__)

CHANNEL = "amy:events"

_relay_task: asyncio.Task | None = None


async def publish(event: dict[str, Any], workspace_id: str | None = None) -> None:
    workspace_id = workspace_id or current_workspace_id_or_none()
    if not workspace_id:
        logger.debug("Dropping event without workspace: %s", event.get("type"))
        return

    if get_settings().queue_backend == "redis":
        from app.core.redis import get_redis

        await get_redis().publish(
            CHANNEL, json.dumps({"workspace_id": workspace_id, "event": event}, default=str)
        )
        return

    from app.api.websocket import manager

    await manager.send_to_workspace(workspace_id, event)


async def _relay_loop() -> None:
    from app.api.websocket import manager
    from app.core.redis import get_redis

    pubsub = get_redis().pubsub()
    await pubsub.subscribe(CHANNEL)
    try:
        while True:
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if not message:
                continue
            try:
                payload = json.loads(message["data"])
                await manager.send_to_workspace(payload["workspace_id"], payload["event"])
            except Exception:  # pragma: no cover - defensive
                logger.exception("Bad event on %s", CHANNEL)
    finally:
        await pubsub.unsubscribe(CHANNEL)
        await pubsub.aclose()


def start_relay() -> None:
    """API instances: forward Redis events to local WebSocket clients."""

    global _relay_task
    if get_settings().queue_backend == "redis" and _relay_task is None:
        _relay_task = asyncio.create_task(_relay_loop())


async def stop_relay() -> None:
    global _relay_task
    if _relay_task is not None:
        _relay_task.cancel()
        try:
            await _relay_task
        except (asyncio.CancelledError, Exception):
            pass
    _relay_task = None

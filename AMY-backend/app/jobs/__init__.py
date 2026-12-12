"""
Background jobs.

``enqueue(name, payload)`` runs a registered handler in the background.

* QUEUE_BACKEND=inprocess (default): the job runs as an asyncio task in
  this process. Simple, but jobs stop with the process.
* QUEUE_BACKEND=redis: the job is pushed to a Redis list and executed by
  ``python -m app.worker`` (any number of workers). API servers stay
  stateless and can be scaled horizontally.

Every payload carries ``workspace_id`` (and ``user_id``); the runner binds
that tenant context before calling the handler, so handlers only ever
see their own workspace's data.
"""

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from app.core.config import get_settings
from app.core.tenancy import current_brand_id, current_user_id, current_workspace_id, tenant

logger = logging.getLogger(__name__)

QUEUE_KEY = "amy:jobs"
CANCEL_CHANNEL = "amy:cancel"

Handler = Callable[[dict[str, Any]], Awaitable[None]]

_HANDLERS: dict[str, Handler] = {}
# task_id -> asyncio.Task running in *this* process
_RUNNING: dict[str, asyncio.Task] = {}


def handler(name: str) -> Callable[[Handler], Handler]:
    def register(fn: Handler) -> Handler:
        _HANDLERS[name] = fn
        return fn

    return register


def _ensure_handlers() -> None:
    if not _HANDLERS:
        from app.jobs import handlers  # noqa: F401  (registers handlers)


async def run_job(name: str, payload: dict[str, Any]) -> None:
    _ensure_handlers()
    fn = _HANDLERS.get(name)
    if fn is None:
        logger.error("Unknown job %s", name)
        return
    with tenant(payload["workspace_id"], payload.get("user_id"), payload.get("brand_id")):
        await fn(payload)


def _track(task_id: str | None, job: asyncio.Task) -> None:
    if not task_id:
        return
    _RUNNING[task_id] = job
    job.add_done_callback(lambda _job: _RUNNING.pop(task_id, None))


async def enqueue(name: str, payload: dict[str, Any]) -> None:
    payload = {
        "workspace_id": current_workspace_id(),
        "user_id": current_user_id(),
        "brand_id": current_brand_id(),
        **payload,
    }
    if get_settings().queue_backend == "redis":
        from app.core.redis import get_redis

        await get_redis().rpush(QUEUE_KEY, json.dumps({"name": name, "payload": payload}))
        return

    job = asyncio.create_task(run_job(name, payload))
    _track(payload.get("task_id"), job)


def cancel_local(task_id: str) -> bool:
    job = _RUNNING.get(task_id)
    if job is not None and not job.done():
        job.cancel()
        return True
    return False


async def cancel(task_id: str) -> None:
    """Stop a running job wherever it runs."""

    if get_settings().queue_backend == "redis":
        from app.core.redis import get_redis

        await get_redis().publish(CANCEL_CHANNEL, task_id)
    cancel_local(task_id)


def running_count() -> int:
    return sum(1 for job in _RUNNING.values() if not job.done())

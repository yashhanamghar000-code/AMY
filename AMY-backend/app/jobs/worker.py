"""Redis job consumer + scheduler loop (run with ``python -m app.worker``)."""

import asyncio
import json
import logging
import signal

from app.core.config import get_settings
from app.core.redis import get_redis
from app.jobs import CANCEL_CHANNEL, QUEUE_KEY, _track, cancel_local, run_job

logger = logging.getLogger(__name__)


async def _cancel_listener() -> None:
    pubsub = get_redis().pubsub()
    await pubsub.subscribe(CANCEL_CHANNEL)
    try:
        while True:
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if message:
                cancel_local(str(message["data"]))
    finally:
        await pubsub.aclose()


async def consume(stop: asyncio.Event) -> None:
    settings = get_settings()
    redis = get_redis()
    slots = asyncio.Semaphore(settings.worker_concurrency)

    async def run(raw: str) -> None:
        try:
            item = json.loads(raw)
            job = asyncio.current_task()
            assert job is not None
            _track(item["payload"].get("task_id"), job)
            await run_job(item["name"], item["payload"])
        except asyncio.CancelledError:
            logger.info("Job cancelled")
        except Exception:
            logger.exception("Job failed")
        finally:
            slots.release()

    while not stop.is_set():
        await slots.acquire()
        popped = await redis.blpop([QUEUE_KEY], timeout=1)
        if popped is None:
            slots.release()
            continue
        asyncio.create_task(run(popped[1]))


async def main() -> None:
    from app.core.logging import configure_logging
    from app.db.session import create_all
    from app.scheduler.service import scheduler_loop

    settings = get_settings()
    configure_logging(settings.log_level)
    settings.validate_for_runtime()
    if settings.queue_backend != "redis":
        raise SystemExit("The worker needs QUEUE_BACKEND=redis and REDIS_URL.")
    if settings.db_auto_create:
        await create_all()

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:  # pragma: no cover - Windows
            pass

    logger.info("AMY worker started (concurrency=%s).", settings.worker_concurrency)
    tasks = [
        asyncio.create_task(_cancel_listener()),
        asyncio.create_task(scheduler_loop(stop)),
    ]
    await consume(stop)
    for task in tasks:
        task.cancel()
    logger.info("AMY worker stopped.")

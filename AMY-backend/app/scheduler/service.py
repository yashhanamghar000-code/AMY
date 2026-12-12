"""
Scheduled publishing.

Schedules are rows in the database (not timers in memory), so they
survive restarts. A poll loop - in the API process for a single
instance, in the worker with Redis - claims due entries atomically and
publishes them; several workers never publish the same post twice.
"""

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from app import events
from app.core.config import get_settings
from app.core.tenancy import current_workspace_id, tenant
from app.repositories import get_store
from app.repositories.workspace_store import claim_due_scheduled_posts
from app.services import usage_service

logger = logging.getLogger(__name__)

MAX_SCHEDULE_AHEAD = timedelta(days=365)


class SchedulerService:
    async def schedule(self, post_id: str, scheduled_at: datetime) -> dict[str, Any]:
        store = get_store()
        if scheduled_at.tzinfo is None:
            scheduled_at = scheduled_at.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        if scheduled_at < now - timedelta(minutes=1):
            raise ValueError("Choose a time in the future.")
        if scheduled_at > now + MAX_SCHEDULE_AHEAD:
            raise ValueError("Posts can be scheduled up to one year ahead.")

        post = await store.get_post(post_id)
        if post is None:
            raise ValueError("Post not found.")
        if post.get("linkedin_post_id"):
            raise ValueError("Post has already been published.")
        if post.get("status") != "APPROVED":
            raise ValueError("Only approved posts can be scheduled.")

        await usage_service.consume(current_workspace_id(), usage_service.SCHEDULED_POSTS)

        updated = await store.update_post_if(post_id, {"APPROVED"}, status="SCHEDULED")
        if updated is None:
            await usage_service.refund(current_workspace_id(), usage_service.SCHEDULED_POSTS)
            raise ValueError("Only approved posts can be scheduled.")

        item = await store.add_scheduled_post(
            {
                "post_id": post_id,
                "post_title": post.get("title", ""),
                "scheduled_at": scheduled_at.isoformat(),
                "status": "SCHEDULED",
            }
        )
        await store.update_post(post_id, scheduled_id=item["id"], scheduled_at=item["scheduled_at"])
        await events.publish({"type": "post.scheduled", "post_id": post_id, "scheduled_id": item["id"]})
        return item

    async def list_scheduled(self) -> list[dict[str, Any]]:
        return await get_store().list_scheduled_posts()

    async def cancel(self, scheduled_id: str) -> bool:
        store = get_store()
        item = await store.update_scheduled_post_if(
            scheduled_id, {"SCHEDULED"}, status="CANCELLED"
        )
        if item is None:
            return False
        # The post goes back to APPROVED so it can be published or rescheduled.
        await store.update_post_if(
            item["post_id"], {"SCHEDULED"}, status="APPROVED", scheduled_id=None, scheduled_at=None
        )
        await usage_service.refund(current_workspace_id(), usage_service.SCHEDULED_POSTS)
        await events.publish({"type": "post.unscheduled", "post_id": item["post_id"]})
        return True


async def _publish_claimed(workspace_id: str, item: dict[str, Any]) -> None:
    from app.services.publishing_service import publish_post

    with tenant(workspace_id):
        store = get_store()
        await store.update_post_if(item["post_id"], {"SCHEDULED"}, status="APPROVED")
        try:
            result = await publish_post(item["post_id"], task_id=f"schedule-{item['id']}")
            await store.update_scheduled_post(item["id"], status="PUBLISHED", result=result)
        except Exception as exc:
            logger.warning("Scheduled publish %s failed: %s", item["id"], exc)
            await store.update_scheduled_post(item["id"], status="FAILED", error=str(exc))
            await store.update_post(item["post_id"], publish_error=str(exc))
            await events.publish(
                {"type": "post.publish_failed", "post_id": item["post_id"], "error": str(exc)}
            )
            from app.services import notification_service

            await notification_service.notify(
                "post.publish_failed", f"Scheduled post not published: {item.get('post_title') or 'post'}",
                body="Open the post to see the error and try again.", link=f"/posts?post={item['post_id']}",
                post_id=item["post_id"], audience="approvers",
            )


async def publish_due(now: datetime | None = None) -> int:
    claimed = await claim_due_scheduled_posts(now or datetime.now(timezone.utc))
    for workspace_id, item in claimed:
        await _publish_claimed(workspace_id, item)
    return len(claimed)


async def scheduler_loop(stop: asyncio.Event | None = None) -> None:
    interval = get_settings().scheduler_poll_seconds
    logger.info("Scheduler started (every %ss).", interval)
    while stop is None or not stop.is_set():
        try:
            await publish_due()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Scheduler iteration failed")
        try:
            from app.services.recurring_service import run_due

            await run_due()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Recurring tasks iteration failed")
        await asyncio.sleep(interval)


scheduler_service = SchedulerService()

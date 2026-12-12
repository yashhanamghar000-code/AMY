"""
In-app notifications (and optional e-mail) for the current workspace.

A notification is one record for the workspace with an ``audience``:
``approvers`` (roles that may approve posts) or ``all`` members. Read state
is per user (``read_by``). New notifications are pushed over the WebSocket
(``notification.created``). E-mail goes only to approvers and only when SMTP
is configured; it carries the title and a link, never post text.
"""

import logging
import time
from typing import Any

from app import events
from app.auth.roles import can
from app.core.config import get_settings
from app.core.tenancy import current_workspace_id
from app.repositories import get_store

logger = logging.getLogger(__name__)

AUDIENCES = ("approvers", "all")
MAX_READ_BY = 200


def visible_to(item: dict[str, Any], role: str | None) -> bool:
    if item.get("audience") == "approvers":
        return can(role, "approve_posts")
    return can(role, "read")


def public(item: dict[str, Any], user_id: str | None) -> dict[str, Any]:
    return {
        "id": item["id"],
        "type": item.get("type", ""),
        "title": item.get("title", ""),
        "body": item.get("body", ""),
        "link": item.get("link", ""),
        "post_id": item.get("post_id"),
        "created_at": item.get("created_at"),
        "read": bool(user_id and user_id in (item.get("read_by") or [])),
    }


async def notify(
    kind: str,
    title: str,
    *,
    body: str = "",
    link: str = "",
    post_id: str | None = None,
    audience: str = "all",
    email: bool = False,
) -> dict[str, Any]:
    """Record a notification, push it live and (optionally) e-mail approvers."""

    item = await get_store().add_notification(
        {
            "type": kind,
            "title": title[:160],
            "body": body[:500],
            "link": link if link.startswith("/") else "",
            "post_id": post_id,
            "audience": audience if audience in AUDIENCES else "all",
            "read_by": [],
            "created_at": time.time(),
        }
    )
    await events.publish({"type": "notification.created", "notification_id": item["id"], "kind": kind})
    if email:
        try:
            await _email_approvers(item)
        except Exception as exc:  # e-mail is best effort; the in-app notification exists
            logger.warning("Notification e-mail failed: %s", type(exc).__name__)
    return item


async def _email_approvers(item: dict[str, Any]) -> int:
    from app.auth.service import list_members
    from app.services.email_service import send_notification

    settings = get_settings()
    if not settings.notification_emails or not settings.smtp_host or not settings.smtp_from:
        return 0
    link = settings.public_app_url.rstrip("/") + (item.get("link") or "/posts")
    sent = 0
    for member in await list_members(current_workspace_id()):
        if can(member.get("role"), "approve_posts") and member.get("email"):
            sent += await send_notification(
                to=member["email"], subject=item["title"], body=item["body"], link=link
            )
    return sent


async def list_for(user_id: str | None, role: str | None, limit: int = 30) -> dict[str, Any]:
    items = [i for i in await get_store().list_notifications(limit=100) if visible_to(i, role)]
    shown = [public(i, user_id) for i in items[:limit]]
    unread = sum(1 for i in items if user_id not in (i.get("read_by") or []))
    return {"items": shown, "unread": unread}


async def mark_read(notification_id: str, user_id: str, role: str | None) -> bool:
    store = get_store()
    item = await store.get_notification(notification_id)
    if item is None or not visible_to(item, role):
        return False
    read_by = list(item.get("read_by") or [])
    if user_id not in read_by:
        read_by = (read_by + [user_id])[-MAX_READ_BY:]
        await store.update_notification(notification_id, read_by=read_by)
    return True


async def mark_all_read(user_id: str, role: str | None) -> int:
    store = get_store()
    count = 0
    for item in await store.list_notifications(limit=100):
        if visible_to(item, role) and user_id not in (item.get("read_by") or []):
            read_by = (list(item.get("read_by") or []) + [user_id])[-MAX_READ_BY:]
            await store.update_notification(item["id"], read_by=read_by)
            count += 1
    return count

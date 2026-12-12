"""Client approval links (G32): a client approves one post without an account.

Token format ``<link id>.<secret>``. Only a SHA-256 of the secret is stored;
links expire, can be revoked and accept one decision.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from typing import Any

from app.core.exceptions import AMYException, bad_request
from app.repositories import get_store
from app.repositories.workspace_store import APPROVAL_LINK, find_record_any_workspace

DEFAULT_DAYS = 7
MAX_DAYS = 30
MAX_ACTIVE_PER_POST = 5


def _hash(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


class LinkUnavailable(AMYException):
    def __init__(self, message: str = "This approval link is not valid. Ask the team for a new one.") -> None:
        super().__init__("LINK_INVALID", message, 404)


def public_link(link: dict[str, Any]) -> dict[str, Any]:
    return {
        k: link.get(k)
        for k in (
            "id",
            "post_id",
            "expires_at",
            "created_at",
            "revoked",
            "decision",
            "reviewer_name",
            "decided_at",
        )
    }


def is_active(link: dict[str, Any], now: float | None = None) -> bool:
    return (
        not link.get("revoked")
        and not link.get("decision")
        and float(link["expires_at"]) > (now or time.time())
    )


async def create(post_id: str, days: int, user_id: str | None) -> tuple[dict[str, Any], str]:
    store = get_store()
    active = [
        lk for lk in await store.list_approval_links() if lk.get("post_id") == post_id and is_active(lk)
    ]
    if len(active) >= MAX_ACTIVE_PER_POST:
        raise bad_request("This post already has several open links. Revoke one first.", "TOO_MANY_LINKS")
    secret = secrets.token_urlsafe(32)
    now = time.time()
    link = await store.add_approval_link(
        {
            "post_id": post_id,
            "secret_hash": _hash(secret),
            "expires_at": now + max(1, min(days, MAX_DAYS)) * 86400,
            "created_by": user_id,
            "created_at": now,
            "status": "OPEN",
            "revoked": False,
            "decision": None,
        }
    )
    return link, f"{link['id']}.{secret}"


async def resolve(token: str) -> tuple[str, dict[str, Any]]:
    """Workspace id and link for a token; constant-time secret check. Raises LinkUnavailable."""

    link_id, _, secret = (token or "").partition(".")
    if not link_id or not secret or len(link_id) > 36 or len(secret) > 100:
        raise LinkUnavailable()
    found = await find_record_any_workspace(APPROVAL_LINK, link_id)
    if not found or not hmac.compare_digest(found[1].get("secret_hash", ""), _hash(secret)):
        raise LinkUnavailable()
    workspace_id, link = found
    if link.get("revoked"):
        raise LinkUnavailable("This approval link was withdrawn by the team.")
    if not link.get("decision") and float(link["expires_at"]) <= time.time():
        raise LinkUnavailable("This approval link has expired. Ask the team for a new one.")
    return workspace_id, link

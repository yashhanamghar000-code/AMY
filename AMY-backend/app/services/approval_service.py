"""
Post approval lifecycle (current workspace).

    DRAFT -> REVIEW -> APPROVED -> (SCHEDULED) -> PUBLISHING -> PUBLISHED

Editing an approved post sends it back to DRAFT so it is re-approved.
"""

from typing import Any

from app.core.exceptions import bad_request, not_found
from app.repositories import get_store
from app.services import notification_service

EDITABLE_FIELDS = ("title", "hook", "body", "cta", "hashtags", "keywords", "visual_concept")
EDITABLE_STATUSES = {"DRAFT", "REVIEW", "APPROVED"}


def _title(post: dict[str, Any]) -> str:
    return str(post.get("title") or post.get("hook") or "Untitled post")[:100]


class ApprovalService:
    async def _get(self, post_id: str) -> dict[str, Any]:
        post = await get_store().get_post(post_id)
        if post is None:
            raise not_found("Post")
        return post

    async def _transition(self, post_id: str, allowed: set[str], message: str, **updates: Any):
        await self._get(post_id)
        post = await get_store().update_post_if(post_id, allowed, **updates)
        if post is None:
            raise bad_request(message, "INVALID_POST_STATUS")
        return post

    async def submit_for_review(self, post_id: str) -> dict[str, Any]:
        before = await self._get(post_id)
        post = await self._transition(
            post_id, {"DRAFT", "REVIEW"}, "Only drafts can be submitted for review.", status="REVIEW"
        )
        if before.get("status") != "REVIEW":
            await notification_service.notify(
                "post.review",
                f"Waiting for approval: {_title(post)}",
                body="A post was sent for approval.",
                link=f"/posts?post={post_id}",
                post_id=post_id,
                audience="approvers",
                email=True,
            )
        return post

    async def approve(self, post_id: str, approved_by: str | None = None) -> dict[str, Any]:
        post = await self._transition(
            post_id,
            {"DRAFT", "REVIEW"},
            "Only draft or review content can be approved.",
            status="APPROVED",
            approved_by=approved_by,
            rejection_reason=None,
        )
        await notification_service.notify(
            "post.approved", f"Approved: {_title(post)}", body="Ready to publish or schedule.",
            link=f"/posts?post={post_id}", post_id=post_id,
        )
        return post

    async def reject(self, post_id: str, reason: str = "") -> dict[str, Any]:
        post = await self._transition(
            post_id,
            {"DRAFT", "REVIEW", "APPROVED"},
            "Published or scheduled posts cannot be rejected.",
            status="DRAFT",
            rejection_reason=reason.strip()[:500] or None,
        )
        await notification_service.notify(
            "post.changes_requested", f"Changes requested: {_title(post)}",
            body=(post.get("rejection_reason") or "")[:300], link=f"/posts?post={post_id}", post_id=post_id,
        )
        return post

    async def edit(self, post_id: str, changes: dict[str, Any]) -> dict[str, Any]:
        updates: dict[str, Any] = {}
        for field in EDITABLE_FIELDS:
            if field in changes and changes[field] is not None:
                value = changes[field]
                if field in ("hashtags", "keywords"):
                    value = [str(item).strip()[:100] for item in value if str(item).strip()][:15]
                else:
                    value = str(value)[:5000]
                updates[field] = value
        if not updates:
            raise bad_request("Nothing to change.")
        return await self._transition(
            post_id,
            EDITABLE_STATUSES,
            "Scheduled or published posts cannot be edited. Cancel the schedule first.",
            status="DRAFT",
            **updates,
        )

    async def delete(self, post_id: str) -> None:
        post = await self._get(post_id)
        if post.get("status") not in EDITABLE_STATUSES | {"FAILED"}:
            raise bad_request("Scheduled or published posts cannot be deleted.", "INVALID_POST_STATUS")
        await get_store().delete_post(post_id)


approval_service = ApprovalService()

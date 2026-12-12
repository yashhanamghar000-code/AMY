"""Comments on drafts (G30): a review thread per post for the team (and client reviewers)."""

import time

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.dependencies import WorkspaceContext, require
from app.auth.roles import can
from app.core.exceptions import bad_request, forbidden, not_found
from app.repositories import get_store
from app.services import audit_service, notification_service

router = APIRouter(prefix="/content", tags=["Comments"])

MAX_COMMENTS_PER_POST = 200


class CommentRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)


class ResolveRequest(BaseModel):
    resolved: bool = True


def _public(comment: dict) -> dict:
    return {
        k: comment.get(k)
        for k in ("id", "post_id", "author_id", "author_name", "source", "text", "resolved", "created_at")
    }


async def _post_or_404(post_id: str) -> dict:
    post = await get_store().get_post(post_id)
    if post is None:
        raise not_found("Post")
    return post


async def post_comments(post_id: str) -> list[dict]:
    items = [c for c in await get_store().list_comments() if c.get("post_id") == post_id]
    return sorted(items, key=lambda c: float(c.get("created_at") or 0))


@router.get("/{post_id}/comments")
async def list_comments(post_id: str, ctx: WorkspaceContext = Depends(require("read"))):
    await _post_or_404(post_id)
    return {"success": True, "data": [_public(c) for c in await post_comments(post_id)]}


@router.post("/{post_id}/comments")
async def add_comment(
    post_id: str, payload: CommentRequest, ctx: WorkspaceContext = Depends(require("read"))
):
    post = await _post_or_404(post_id)
    text = payload.text.strip()
    if not text:
        raise bad_request("Write a comment first.", "EMPTY_COMMENT")
    if len(await post_comments(post_id)) >= MAX_COMMENTS_PER_POST:
        raise bad_request("This post has too many comments.", "TOO_MANY_COMMENTS")
    author = ctx.user.full_name or ctx.user.email.split("@")[0]
    comment = await get_store().add_comment(
        {
            "post_id": post_id,
            "author_id": ctx.user.id,
            "author_name": author[:80],
            "source": "team",
            "text": text,
            "resolved": False,
            "created_at": time.time(),
        }
    )
    await audit_service.record("comment.added", target=post_id)
    await notification_service.notify(
        "comment.added",
        f"{author[:40]} commented on “{(post.get('title') or 'a post')[:60]}”",
        body=text[:200],
        link=f"/posts?post={post_id}",
        post_id=post_id,
    )
    return {"success": True, "data": _public(comment)}


async def _comment(post_id: str, comment_id: str) -> dict:
    comment = await get_store().get_comment(comment_id)
    if comment is None or comment.get("post_id") != post_id:
        raise not_found("Comment")
    return comment


@router.post("/{post_id}/comments/{comment_id}/resolve")
async def resolve_comment(
    post_id: str,
    comment_id: str,
    payload: ResolveRequest,
    ctx: WorkspaceContext = Depends(require("edit_posts")),
):
    await _comment(post_id, comment_id)
    comment = await get_store().update_comment(comment_id, resolved=payload.resolved)
    return {"success": True, "data": _public(comment)}


@router.delete("/{post_id}/comments/{comment_id}")
async def delete_comment(post_id: str, comment_id: str, ctx: WorkspaceContext = Depends(require("read"))):
    comment = await _comment(post_id, comment_id)
    if comment.get("author_id") != ctx.user.id and not can(ctx.role, "manage_members"):
        raise forbidden("You can delete only your own comments.")
    await get_store().delete_comment(comment_id)
    await audit_service.record("comment.deleted", target=post_id)
    return {"success": True, "data": {"id": comment_id, "deleted": True}}

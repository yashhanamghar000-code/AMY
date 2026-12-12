"""Client approval links (G32).

Team: ``/content/{post_id}/approval-links`` (approve_posts). Client (no account):
``/public/approvals/{token}`` to read one post and approve it or ask for changes.
Public routes are rate limited by IP and only ever see that one post.
"""

import time
from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.api.dependencies import WorkspaceContext, limit_by_ip, require
from app.core.exceptions import bad_request, not_found
from app.core.tenancy import tenant
from app.repositories import get_store
from app.services import approval_link_service as links
from app.services import audit_service, notification_service
from app.services.approval_service import approval_service
from app.storage_backends import get_storage

router = APIRouter(tags=["Client approval"])
public_limit = limit_by_ip("client-approval", "rate_limit_auth_per_minute")

MIME = {"png": "image/png", "jpg": "image/jpeg"}


class LinkRequest(BaseModel):
    days: int = Field(links.DEFAULT_DAYS, ge=1, le=links.MAX_DAYS)


class DecisionRequest(BaseModel):
    decision: Literal["approve", "changes"]
    name: str = Field(..., min_length=1, max_length=80)
    comment: str = Field("", max_length=2000)


# ---------------------------------------------------------------- team side


@router.get("/content/{post_id}/approval-links")
async def list_links(post_id: str, ctx: WorkspaceContext = Depends(require("approve_posts"))):
    items = [lk for lk in await get_store().list_approval_links() if lk.get("post_id") == post_id]
    items.sort(key=lambda lk: -float(lk.get("created_at") or 0))
    return {
        "success": True,
        "data": [{**links.public_link(lk), "active": links.is_active(lk)} for lk in items],
    }


@router.post("/content/{post_id}/approval-links")
async def create_link(
    post_id: str, payload: LinkRequest, ctx: WorkspaceContext = Depends(require("approve_posts"))
):
    """The token is returned once; only its hash is stored."""

    post = await get_store().get_post(post_id)
    if post is None:
        raise not_found("Post")
    if post.get("status") not in {"DRAFT", "REVIEW"}:
        raise bad_request("Only drafts or posts in review can be sent to a client.", "INVALID_POST_STATUS")
    if post.get("status") == "DRAFT":
        await approval_service.submit_for_review(post_id)
    link, token = await links.create(post_id, payload.days, ctx.user.id)
    await audit_service.record("approval_link.created", target=post_id)
    return {"success": True, "data": {**links.public_link(link), "active": True, "path": f"/approve/{token}"}}


@router.delete("/content/{post_id}/approval-links/{link_id}")
async def revoke_link(post_id: str, link_id: str, ctx: WorkspaceContext = Depends(require("approve_posts"))):
    store = get_store()
    link = next((lk for lk in await store.list_approval_links() if lk["id"] == link_id), None)
    if link is None or link.get("post_id") != post_id:
        raise not_found("Approval link")
    await store.update_approval_link(link_id, status="REVOKED", revoked=True)
    await audit_service.record("approval_link.revoked", target=post_id)
    return {"success": True, "data": {"id": link_id, "revoked": True}}


# -------------------------------------------------------------- client side


async def _view(link: dict) -> dict:
    store = get_store()
    post = await store.get_post(link["post_id"])
    if post is None:
        raise links.LinkUnavailable("This post was deleted by the team.")
    with tenant(store.workspace_id, None, post.get("brand_id")):
        profile = await get_store().get_company_profile()
    return {
        "company": profile.get("company_name") or "",
        "post": {k: post.get(k) for k in ("title", "hook", "body", "cta", "hashtags")},
        "status": post.get("status"),
        "has_poster": bool(post.get("image_asset_id")),
        "expires_at": link.get("expires_at"),
        "decision": link.get("decision"),
        "reviewer_name": link.get("reviewer_name"),
        "decided_at": link.get("decided_at"),
        "can_decide": links.is_active(link) and post.get("status") in {"DRAFT", "REVIEW"},
    }


@router.get("/public/approvals/{token}", dependencies=[Depends(public_limit)])
async def view_post(token: str):
    workspace_id, link = await links.resolve(token)
    with tenant(workspace_id):
        return {"success": True, "data": await _view(link)}


@router.get("/public/approvals/{token}/poster", dependencies=[Depends(public_limit)])
async def view_poster(token: str, format: Literal["png", "jpg"] = Query("jpg")):
    workspace_id, link = await links.resolve(token)
    with tenant(workspace_id):
        store = get_store()
        post = await store.get_post(link["post_id"])
        asset = await store.get_asset(post["image_asset_id"]) if post and post.get("image_asset_id") else None
    key = ((asset or {}).get("formats") or {}).get(format) if asset else None
    if not key:
        raise not_found("Poster")
    try:
        content = await get_storage().read(key)
    except FileNotFoundError:
        raise not_found("Poster")
    return Response(
        content,
        media_type=MIME[format],
        headers={"Cache-Control": "private, max-age=600", "X-Content-Type-Options": "nosniff"},
    )


@router.post("/public/approvals/{token}", dependencies=[Depends(public_limit)])
async def decide(token: str, payload: DecisionRequest):
    workspace_id, link = await links.resolve(token)
    name = " ".join(payload.name.split())[:80]
    comment = payload.comment.strip()
    if payload.decision == "changes" and not comment:
        raise bad_request("Tell the team what to change.", "COMMENT_REQUIRED")
    with tenant(workspace_id):
        store = get_store()
        if not links.is_active(link):
            raise bad_request("A decision was already made with this link.", "ALREADY_DECIDED")
        # Claim the link first so two submissions cannot both act.
        claimed = await store.update_approval_link(
            link["id"],
            expected_status={"OPEN"},
            status="DECIDED",
            decision=payload.decision,
            reviewer_name=name,
            decided_at=time.time(),
        )
        if claimed is None:
            raise bad_request("A decision was already made with this link.", "ALREADY_DECIDED")
        post_id = link["post_id"]
        try:
            if payload.decision == "approve":
                await approval_service.approve(post_id, approved_by=f"client:{name}")
            else:
                await approval_service.reject(post_id, f"Client ({name}): {comment}")
        except Exception:
            await store.update_approval_link(
                link["id"], status="OPEN", decision=None, reviewer_name=None, decided_at=None
            )
            raise
        if comment:
            await store.add_comment(
                {
                    "post_id": post_id,
                    "author_id": None,
                    "author_name": name,
                    "source": "client",
                    "text": comment,
                    "resolved": False,
                    "created_at": time.time(),
                }
            )
        post = await store.get_post(post_id) or {}
        verb = "approved" if payload.decision == "approve" else "asked for changes on"
        await notification_service.notify(
            f"client.{payload.decision}",
            f"Client {name} {verb} “{(post.get('title') or 'a post')[:60]}”",
            body=comment[:300],
            link=f"/posts?post={post_id}",
            post_id=post_id,
            audience="approvers",
            email=True,
        )
        await audit_service.record(
            f"approval_link.{payload.decision}",
            target=post_id,
            workspace_id=workspace_id,
            details={"reviewer": name},
        )
        return {
            "success": True,
            "data": await _view(
                {**link, "decision": payload.decision, "reviewer_name": name, "decided_at": time.time()}
            ),
        }

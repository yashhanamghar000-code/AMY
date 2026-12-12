"""Post versions for Instagram, X and Facebook (I38): text to copy and a resized poster.

AMY does not publish to these networks; nothing here is stored or sent anywhere.
"""

import re
from typing import Literal

from fastapi import APIRouter, Depends
from fastapi.responses import Response

from app.api.dependencies import WorkspaceContext, _bind_brand, require
from app.core.exceptions import bad_request, not_found
from app.repositories import get_store
from app.services import adapt_service, image_service

router = APIRouter(prefix="/content", tags=["Other networks"])

Platform = Literal["instagram", "x", "facebook"]


async def _post_profile(post: dict) -> dict:
    """The profile of the post's own brand (a download link cannot send the brand header)."""

    await _bind_brand(post.get("brand_id"))
    return await get_store().get_company_profile()


@router.get("/{post_id}/adaptations")
async def list_adaptations(post_id: str, ctx: WorkspaceContext = Depends(require("read"))):
    store = get_store()
    post = await store.get_post(post_id)
    if post is None:
        raise not_found("Post")
    profile = await _post_profile(post)
    asset = await store.get_asset(post["image_asset_id"]) if post.get("image_asset_id") else None
    resizable = bool(asset and asset.get("asset_type") == "poster" and asset.get("poster"))
    return {
        "success": True,
        "data": {
            "post_id": post_id,
            "has_poster": resizable,
            "versions": adapt_service.adapt(post, profile),
            "note": "AMY prepares these versions only; copy them into each network yourself.",
        },
    }


@router.get("/{post_id}/adaptations/{platform}/poster")
async def adapted_poster(post_id: str, platform: Platform, ctx: WorkspaceContext = Depends(require("read"))):
    """The post's poster at the network's size (PNG download). The post keeps its own poster."""

    store = get_store()
    post = await store.get_post(post_id)
    if post is None:
        raise not_found("Post")
    asset = await store.get_asset(post["image_asset_id"]) if post.get("image_asset_id") else None
    if not asset or asset.get("asset_type") != "poster" or not asset.get("poster"):
        raise bad_request("This post has no poster to resize. Create a poster first.", "NO_POSTER")
    profile = await _post_profile(post)
    ratio = adapt_service.PLATFORMS[platform]["ratio"]
    try:
        png = await image_service.poster_copy_png(asset, profile, ratio)
    except (ValueError, FileNotFoundError) as exc:
        raise bad_request(
            str(exc) if isinstance(exc, ValueError) else "The poster file is missing.", "NO_POSTER"
        )
    slug = re.sub(r"[^a-z0-9]+", "-", str(post.get("title") or "post").lower()).strip("-")[:40] or "post"
    return Response(
        png,
        media_type="image/png",
        headers={
            "Content-Disposition": f'attachment; filename="{slug}-{platform}.png"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )

"""Generated files (images), served only to members of the workspace."""

from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import RedirectResponse, Response

from app.api.dependencies import WorkspaceContext, require
from app.core.exceptions import not_found
from app.repositories import get_store
from app.storage_backends import get_storage

router = APIRouter(prefix="/assets", tags=["Assets"])


@router.get("")
async def list_assets(ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": await get_store().list_assets()}


MIME = {"png": "image/png", "jpg": "image/jpeg", "svg": "image/svg+xml", "pdf": "application/pdf"}

# What the editor needs; storage keys and prompts stay on the server.
PUBLIC_FIELDS = (
    "id", "post_id", "asset_type", "mime_type", "width", "height",
    "background_asset_id", "poster", "concept", "created_at", "slides", "pages",
)


def public_asset(asset: dict) -> dict:
    out = {k: asset.get(k) for k in PUBLIC_FIELDS if k in asset}
    out["formats"] = sorted((asset.get("formats") or {}).keys())
    return out


@router.get("/{asset_id}")
async def asset_details(asset_id: str, ctx: WorkspaceContext = Depends(require("read"))):
    asset = await get_store().get_asset(asset_id)
    if asset is None:
        raise not_found("Asset")
    return {"success": True, "data": public_asset(asset)}


@router.get("/{asset_id}/file")
async def asset_file(
    asset_id: str,
    format: Literal["png", "jpg", "svg", "pdf"] | None = Query(None),
    page: int | None = Query(None, ge=1, le=20),
    download: bool = Query(False),
    ctx: WorkspaceContext = Depends(require("read")),
):
    asset = await get_store().get_asset(asset_id)
    if asset is None or not asset.get("storage_key"):
        raise not_found("Asset")
    key = asset["storage_key"]
    mime = asset.get("mime_type") or "application/octet-stream"
    if format:
        key = (asset.get("formats") or {}).get(format)
        if not key:
            raise not_found("Asset format")
        mime = MIME[format]
    if page is not None:  # carousel page preview
        pages = asset.get("page_keys") or []
        if page > len(pages):
            raise not_found("Page")
        key, mime, format = pages[page - 1], MIME["png"], "png"
    storage = get_storage()
    url = await storage.public_url(key)
    if url:
        return RedirectResponse(url, status_code=302)
    try:
        content = await storage.read(key)
    except FileNotFoundError:
        raise not_found("Asset file")
    disposition = {}
    if download:
        ext = format or key.rsplit(".", 1)[-1]
        disposition = {"Content-Disposition": f'attachment; filename="amy-{asset_id[:8]}.{ext}"'}
    return Response(
        content,
        media_type=mime,
        headers={
            **disposition,
            "Cache-Control": "private, max-age=3600",
            "X-Content-Type-Options": "nosniff",
            # SVGs must never execute scripts when opened directly.
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
        },
    )

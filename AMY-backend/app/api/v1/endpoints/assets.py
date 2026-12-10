"""Generated files (images), served only to members of the workspace."""

from fastapi import APIRouter, Depends
from fastapi.responses import RedirectResponse, Response

from app.api.dependencies import WorkspaceContext, require
from app.core.exceptions import not_found
from app.repositories import get_store
from app.storage_backends import get_storage

router = APIRouter(prefix="/assets", tags=["Assets"])


@router.get("")
async def list_assets(ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": await get_store().list_assets()}


@router.get("/{asset_id}/file")
async def asset_file(asset_id: str, ctx: WorkspaceContext = Depends(require("read"))):
    asset = await get_store().get_asset(asset_id)
    if asset is None or not asset.get("storage_key"):
        raise not_found("Asset")
    storage = get_storage()
    url = await storage.public_url(asset["storage_key"])
    if url:
        return RedirectResponse(url, status_code=302)
    try:
        content = await storage.read(asset["storage_key"])
    except FileNotFoundError:
        raise not_found("Asset file")
    return Response(
        content,
        media_type=asset.get("mime_type") or "application/octet-stream",
        headers={
            "Cache-Control": "private, max-age=3600",
            "X-Content-Type-Options": "nosniff",
            # SVGs must never execute scripts when opened directly.
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
        },
    )

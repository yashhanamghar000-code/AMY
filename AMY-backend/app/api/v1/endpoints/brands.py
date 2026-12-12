"""Brands inside a workspace (G31, agencies).

A brand overrides parts of the workspace profile (name, voice, colours, audience,
hashtags, ...). The client picks one with the ``X-AMY-Brand`` header; tasks,
recurring rules and posts remember it, and agents read the merged profile.
"""

import time

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.dependencies import WorkspaceContext, require
from app.core.exceptions import bad_request, not_found
from app.repositories import get_store
from app.repositories.company_profile import LIST_FIELDS, TEXT_FIELDS, normalize_profile
from app.services import audit_service

router = APIRouter(prefix="/brands", tags=["Brands"])

MAX_BRANDS = 10


class BrandRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    profile: dict = Field(default_factory=dict)


class BrandUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=80)
    profile: dict | None = None


def clean_overrides(values: dict) -> dict:
    """Keep known profile fields that are filled in, cleaned like the workspace profile."""

    known = [k for k in values if k in TEXT_FIELDS or k in LIST_FIELDS]
    cleaned = normalize_profile({k: values[k] for k in known})
    return {k: cleaned[k] for k in known if cleaned[k] not in ("", [], None)}


def _public(brand: dict) -> dict:
    return {
        "id": brand["id"],
        "name": brand.get("name", ""),
        "profile": brand.get("profile") or {},
        "created_at": brand.get("created_at"),
    }


@router.get("")
async def list_brands(ctx: WorkspaceContext = Depends(require("read"))):
    brands = sorted(await get_store().list_brands(), key=lambda b: str(b.get("name", "")).lower())
    return {"success": True, "data": [_public(b) for b in brands]}


@router.post("")
async def create_brand(payload: BrandRequest, ctx: WorkspaceContext = Depends(require("manage_profile"))):
    store = get_store()
    brands = await store.list_brands()
    if len(brands) >= MAX_BRANDS:
        raise bad_request(f"A company can have up to {MAX_BRANDS} brands.", "TOO_MANY_BRANDS")
    name = " ".join(payload.name.split())
    if any(str(b.get("name", "")).lower() == name.lower() for b in brands):
        raise bad_request("A brand with this name already exists.", "DUPLICATE_BRAND")
    brand = await store.add_brand(
        {"name": name, "profile": clean_overrides(payload.profile), "created_at": time.time()}
    )
    await audit_service.record("brand.created", target=brand["id"])
    return {"success": True, "data": _public(brand)}


@router.patch("/{brand_id}")
async def update_brand(
    brand_id: str, payload: BrandUpdate, ctx: WorkspaceContext = Depends(require("manage_profile"))
):
    store = get_store()
    if await store.get_brand(brand_id) is None:
        raise not_found("Brand")
    changes: dict = {}
    if payload.name is not None:
        changes["name"] = " ".join(payload.name.split())
    if payload.profile is not None:
        changes["profile"] = clean_overrides(payload.profile)
    brand = await store.update_brand(brand_id, **changes)
    await audit_service.record("brand.updated", target=brand_id)
    return {"success": True, "data": _public(brand)}


@router.delete("/{brand_id}")
async def delete_brand(brand_id: str, ctx: WorkspaceContext = Depends(require("manage_profile"))):
    """Posts keep their brand id (the profile falls back to the workspace profile)."""

    if not await get_store().delete_brand(brand_id):
        raise not_found("Brand")
    await audit_service.record("brand.deleted", target=brand_id)
    return {"success": True, "data": {"id": brand_id, "deleted": True}}

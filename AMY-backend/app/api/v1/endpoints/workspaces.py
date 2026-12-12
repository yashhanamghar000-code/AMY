"""Workspaces (companies), company profile, members, invitations, usage, audit."""

import asyncio
import io
import tempfile
import time
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from pydantic import BaseModel, Field

from app.api.dependencies import WorkspaceContext, current_user, limit_commands, require
from app.auth import roles, service
from app.billing.plans import get_plan
from app.core.config import get_settings
from app.core.exceptions import bad_request
from app.db.models import User
from app.repositories import get_store
from app.repositories.company_profile import missing_onboarding_fields
from app.services import audit_service, email_service, usage_service
from app.storage_backends import get_storage

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class WorkspaceRename(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class ProfileUpdate(BaseModel):
    company_name: str | None = None
    website: str | None = None
    industry: str | None = None
    description: str | None = None
    region: str | None = None
    language: str | None = None
    brand_voice: str | None = None
    preferred_cta: str | None = None
    visual_style: str | None = None
    target_audience: list[str] | str | None = None
    services: list[str] | str | None = None
    content_pillars: list[str] | str | None = None
    preferred_hashtags: list[str] | str | None = None
    topics_to_avoid: list[str] | str | None = None
    competitors: list[str] | str | None = None
    brand_colors: list[str] | str | None = None
    voice_examples: list[str] | str | None = None


class VoiceSamples(BaseModel):
    samples: list[str] = Field(min_length=3, max_length=10)


class RoleChange(BaseModel):
    role: str


class InviteCreate(BaseModel):
    email: str = Field(max_length=320)
    role: str = roles.EDITOR


@router.get("")
async def list_my_workspaces(user: User = Depends(current_user)):
    return {"success": True, "data": await service.list_workspaces(user.id)}


@router.post("")
async def create_workspace(payload: WorkspaceCreate, user: User = Depends(current_user)):
    workspace = await service.create_workspace(user, payload.name)
    await audit_service.record("workspace.created", workspace_id=workspace["id"], user_id=user.id)
    return {"success": True, "data": workspace}


@router.get("/current")
async def current_workspace(ctx: WorkspaceContext = Depends(require("read"))):
    return {
        "success": True,
        "data": {
            **service.workspace_public(ctx.workspace, ctx.role),
            "capabilities": [cap for cap in roles.CAPABILITIES if roles.can(ctx.role, cap)],
        },
    }


@router.patch("/current")
async def rename_workspace(
    payload: WorkspaceRename, ctx: WorkspaceContext = Depends(require("manage_profile"))
):
    workspace = await service.rename_workspace(ctx.workspace_id, payload.name)
    await audit_service.record("workspace.renamed", target=workspace.name)
    return {"success": True, "data": service.workspace_public(workspace, ctx.role)}


# ----------------------------------------------------------------------
# Company profile / onboarding
# ----------------------------------------------------------------------


@router.get("/current/profile")
async def get_profile(ctx: WorkspaceContext = Depends(require("read"))):
    profile = await get_store().get_company_profile(raw=True)
    return {
        "success": True,
        "data": {
            "profile": profile,
            "missing": missing_onboarding_fields(profile),
            "onboarding_completed": ctx.workspace.onboarding_completed,
        },
    }


@router.put("/current/profile")
async def update_profile(payload: ProfileUpdate, ctx: WorkspaceContext = Depends(require("manage_profile"))):
    updates = payload.model_dump(exclude_none=True)
    profile = await get_store().update_company_profile(**updates)
    await audit_service.record("profile.updated", details={"fields": sorted(updates)})
    return {
        "success": True,
        "data": {"profile": profile, "missing": missing_onboarding_fields(profile)},
    }


@router.post("/current/profile/voice", dependencies=[Depends(limit_commands)])
async def learn_brand_voice(
    payload: VoiceSamples, ctx: WorkspaceContext = Depends(require("manage_profile"))
):
    """Describe the voice of 3-10 pasted posts. Returns a proposal; nothing is saved."""

    from app.services import writing_service

    samples = [s[:3000] for s in payload.samples]
    await usage_service.consume(ctx.workspace_id, usage_service.AI_RUNS)
    try:
        data = await writing_service.learn_voice(samples, await get_store().get_company_profile(raw=True))
    except ValueError as exc:
        raise bad_request(str(exc), "VOICE_SAMPLES") from exc
    return {"success": True, "data": data}


MAX_LOGO_BYTES = 2_000_000


@router.post("/current/profile/logo")
async def upload_logo(
    file: UploadFile = File(...),
    ctx: WorkspaceContext = Depends(require("manage_profile")),
):
    """Brand logo for posters. Re-encoded as PNG (strips metadata and payloads)."""

    data = await file.read(MAX_LOGO_BYTES + 1)
    if len(data) > MAX_LOGO_BYTES:
        raise bad_request("The logo must be smaller than 2 MB.", "LOGO_TOO_LARGE")
    try:
        png = await asyncio.to_thread(_logo_to_png, data)
    except ValueError as exc:
        raise bad_request(str(exc), "LOGO_INVALID") from exc

    asset_id = str(uuid4())
    key = f"workspaces/{ctx.workspace_id}/brand/{asset_id}.png"
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as handle:
        handle.write(png)
        tmp = Path(handle.name)
    await get_storage().save(tmp, key, "image/png")
    await get_store().add_asset(
        {
            "id": asset_id,
            "asset_type": "logo",
            "storage_key": key,
            "mime_type": "image/png",
            "created_at": time.time(),
        }
    )
    profile = await get_store().update_company_profile(logo_asset_id=asset_id)
    await audit_service.record("profile.logo_updated")
    return {"success": True, "data": {"profile": profile, "missing": missing_onboarding_fields(profile)}}


@router.delete("/current/profile/logo")
async def remove_logo(ctx: WorkspaceContext = Depends(require("manage_profile"))):
    profile = await get_store().update_company_profile(logo_asset_id="")
    await audit_service.record("profile.logo_removed")
    return {"success": True, "data": {"profile": profile, "missing": missing_onboarding_fields(profile)}}


def _logo_to_png(data: bytes) -> bytes:
    from PIL import Image, UnidentifiedImageError

    Image.MAX_IMAGE_PIXELS = 25_000_000
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in {"PNG", "JPEG", "WEBP"}:
                raise ValueError("Upload a PNG, JPEG or WebP logo.")
            image = image.convert("RGBA")
            image.thumbnail((1200, 1200))
            out = io.BytesIO()
            image.save(out, "PNG", optimize=True)
            return out.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError("The file is not a valid image.") from exc


@router.post("/current/onboarding/complete")
async def complete_onboarding(ctx: WorkspaceContext = Depends(require("manage_profile"))):
    profile = await get_store().get_company_profile(raw=True)
    missing = missing_onboarding_fields(profile)
    if missing:
        raise bad_request(
            "Please fill in: " + ", ".join(field.replace("_", " ") for field in missing),
            "PROFILE_INCOMPLETE",
        )
    await service.set_onboarding_completed(ctx.workspace_id)
    if profile.get("company_name") and profile["company_name"] != ctx.workspace.name:
        await service.rename_workspace(ctx.workspace_id, profile["company_name"])
    await audit_service.record("workspace.onboarded")
    return {"success": True, "data": {"onboarding_completed": True}}


# ----------------------------------------------------------------------
# Members and invitations
# ----------------------------------------------------------------------


@router.get("/current/members")
async def members(ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": await service.list_members(ctx.workspace_id)}


@router.patch("/current/members/{user_id}")
async def change_role(
    user_id: str, payload: RoleChange, ctx: WorkspaceContext = Depends(require("manage_members"))
):
    await service.change_member_role(ctx.workspace_id, ctx.role, user_id, payload.role)
    await audit_service.record("member.role_changed", target=user_id, details={"role": payload.role})
    return {"success": True, "data": await service.list_members(ctx.workspace_id)}


@router.delete("/current/members/{user_id}")
async def remove_member(user_id: str, ctx: WorkspaceContext = Depends(require("read"))):
    # Anyone may leave; removing others needs manage_members.
    if user_id != ctx.user.id:
        ctx.require("manage_members")
    await service.remove_member(ctx.workspace_id, ctx.role, user_id)
    await audit_service.record("member.removed", target=user_id)
    return {"success": True, "data": {"removed": user_id}}


@router.get("/current/invitations")
async def invitations(ctx: WorkspaceContext = Depends(require("manage_members"))):
    return {"success": True, "data": await service.list_invitations(ctx.workspace_id)}


@router.post("/current/invitations")
async def invite(
    payload: InviteCreate, request: Request, ctx: WorkspaceContext = Depends(require("manage_members"))
):
    if payload.role == roles.ADMIN and not roles.role_at_least(ctx.role, roles.ADMIN):
        raise bad_request("You cannot invite admins.")
    plan = get_plan(ctx.workspace.plan)
    invitation, token = await service.create_invitation(
        ctx.workspace_id, ctx.user.id, payload.email, payload.role, plan.members
    )
    link = f"{get_settings().public_app_url.rstrip('/')}/invite/{token}"
    sent = await email_service.send_invitation(
        to=invitation.email,
        workspace_name=ctx.workspace.name,
        inviter=ctx.user.full_name or ctx.user.email,
        link=link,
    )
    await audit_service.record("member.invited", target=invitation.email, details={"role": invitation.role})
    return {
        "success": True,
        "data": {
            "id": invitation.id,
            "email": invitation.email,
            "role": invitation.role,
            "email_sent": sent,
            # Shown once to the admin so it can be shared when e-mail is not configured.
            "invite_link": link,
        },
    }


@router.delete("/current/invitations/{invitation_id}")
async def revoke_invite(invitation_id: str, ctx: WorkspaceContext = Depends(require("manage_members"))):
    await service.revoke_invitation(ctx.workspace_id, invitation_id)
    await audit_service.record("member.invite_revoked", target=invitation_id)
    return {"success": True, "data": {"revoked": invitation_id}}


# ----------------------------------------------------------------------
# Usage and audit log
# ----------------------------------------------------------------------


@router.get("/current/usage")
async def usage(ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": await usage_service.usage_summary(ctx.workspace_id)}


@router.get("/current/usage/monthly")
async def usage_monthly(
    months: int = Query(6, ge=1, le=12), ctx: WorkspaceContext = Depends(require("read"))
):
    """Posts, images, AI runs and GPU time per month (G33)."""

    return {"success": True, "data": await usage_service.monthly(ctx.workspace_id, months)}


@router.get("/current/audit-log")
async def audit_log(ctx: WorkspaceContext = Depends(require("view_audit_log"))):
    return {"success": True, "data": await audit_service.list_entries(ctx.workspace_id)}

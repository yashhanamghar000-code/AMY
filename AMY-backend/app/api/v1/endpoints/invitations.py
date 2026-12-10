"""Invitation links: preview (public) and accept (signed-in user)."""

from fastapi import APIRouter, Depends

from app.api.dependencies import current_user
from app.auth import service
from app.db.models import User
from app.services import audit_service

router = APIRouter(prefix="/invitations", tags=["Invitations"])


@router.get("/{token}")
async def preview(token: str):
    return {"success": True, "data": await service.preview_invitation(token)}


@router.post("/{token}/accept")
async def accept(token: str, user: User = Depends(current_user)):
    workspace = await service.accept_invitation(token, user)
    await audit_service.record("member.joined", workspace_id=workspace["id"], user_id=user.id)
    return {"success": True, "data": workspace}

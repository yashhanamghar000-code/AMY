"""In-app notifications for the current member (approvals, plans, failures)."""

from fastapi import APIRouter, Depends

from app.api.dependencies import WorkspaceContext, require
from app.core.exceptions import not_found
from app.services import notification_service

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("")
async def list_notifications(ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": await notification_service.list_for(ctx.user.id, ctx.role)}


@router.post("/read-all")
async def read_all(ctx: WorkspaceContext = Depends(require("read"))):
    count = await notification_service.mark_all_read(ctx.user.id, ctx.role)
    return {"success": True, "data": {"marked": count}}


@router.post("/{notification_id}/read")
async def read_one(notification_id: str, ctx: WorkspaceContext = Depends(require("read"))):
    if not await notification_service.mark_read(notification_id, ctx.user.id, ctx.role):
        raise not_found("Notification")
    return {"success": True, "data": {"id": notification_id, "read": True}}

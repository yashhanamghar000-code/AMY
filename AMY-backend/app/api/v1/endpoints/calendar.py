from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.dependencies import WorkspaceContext, require
from app.core.exceptions import bad_request, not_found
from app.scheduler.service import scheduler_service
from app.services import audit_service

router = APIRouter(prefix="/calendar", tags=["Calendar"])


class ScheduleRequest(BaseModel):
    post_id: str = ""
    scheduled_at: str = ""


@router.get("")
async def list_calendar(ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": await scheduler_service.list_scheduled()}


@router.post("/schedule")
async def schedule_post(payload: ScheduleRequest, ctx: WorkspaceContext = Depends(require("publish_posts"))):
    if not payload.post_id.strip():
        raise bad_request("post_id is required.")
    if not payload.scheduled_at.strip():
        raise bad_request("scheduled_at is required.")
    try:
        when = datetime.fromisoformat(payload.scheduled_at.strip().replace("Z", "+00:00"))
        result = await scheduler_service.schedule(payload.post_id.strip(), when)
    except ValueError as exc:
        raise bad_request(str(exc), "SCHEDULE_FAILED")
    await audit_service.record(
        "post.scheduled", target=payload.post_id, details={"at": result["scheduled_at"]}
    )
    return {"success": True, "data": result}


@router.post("/{scheduled_id}/cancel")
async def cancel_scheduled_post(scheduled_id: str, ctx: WorkspaceContext = Depends(require("publish_posts"))):
    if not await scheduler_service.cancel(scheduled_id):
        raise not_found("Scheduled post")
    await audit_service.record("post.unscheduled", target=scheduled_id)
    return {"success": True, "data": {"id": scheduled_id, "status": "CANCELLED"}}

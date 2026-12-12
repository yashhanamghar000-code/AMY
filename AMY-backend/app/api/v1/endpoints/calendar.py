from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.api.dependencies import WorkspaceContext, limit_commands, require
from app.core.exceptions import bad_request, not_found
from app.orchestrator.task_manager import TaskManager
from app.repositories import get_store
from app.scheduler.service import scheduler_service
from app.services import audit_service, planning_service, usage_service

task_manager = TaskManager()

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


class AutopilotRequest(BaseModel):
    weeks: int = Field(4, ge=1, le=planning_service.MAX_WEEKS)
    weekdays: list[int] = Field(default_factory=lambda: [1, 3], min_length=1, max_length=7)
    time: str = Field("09:00", max_length=5)
    timezone: str = Field("UTC", max_length=64)
    with_posters: bool = True
    background: Literal["brand", "ai"] = "brand"
    tone: str | None = Field(None, max_length=20)


@router.post("/autopilot", dependencies=[Depends(limit_commands)])
async def autopilot(payload: AutopilotRequest, ctx: WorkspaceContext = Depends(require("run_agents"))):
    """Plan posts (+ posters) for the coming weeks. They wait for approval; nothing is published."""

    try:
        slots = planning_service.plan_slots(payload.weeks, payload.weekdays, payload.time, payload.timezone)
        planning_service.rotate_pillars(await get_store().get_company_profile(), [], 1)
    except ValueError as exc:
        raise bad_request(str(exc), "BAD_PLAN") from exc
    if len(slots) > 40:
        raise bad_request("Plan at most 40 posts at once.", "BAD_PLAN")
    # Every post is one AI run; charge them all now so a plan never stops halfway on the limit.
    await usage_service.consume(ctx.workspace_id, usage_service.AI_RUNS, len(slots))
    task = await task_manager.create_task(
        command=f"Plan {payload.weeks} week(s) of posts",
        task_type="CONTENT_PLAN",
        input={**payload.model_dump(exclude_none=True), "prepaid": len(slots)},
    )
    await task_manager.start(task)
    await audit_service.record("plan.started", details={"posts": len(slots), "weeks": payload.weeks})
    return {"success": True, "data": {"task_id": task["id"], "status": "QUEUED", "posts": len(slots)}}


PLANNED_FIELDS = ("id", "title", "status", "pillar", "planned_at", "scheduled_at", "image_asset_id")


@router.get("/planned")
async def planned_posts(ctx: WorkspaceContext = Depends(require("read"))):
    """Posts AMY planned for a date that are not published yet (they need approval + scheduling)."""

    posts = [
        {k: p.get(k) for k in PLANNED_FIELDS}
        for p in await get_store().list_posts()
        if p.get("planned_at") and p.get("status") not in ("PUBLISHED", "PUBLISHING")
    ]
    return {"success": True, "data": sorted(posts, key=lambda p: p["planned_at"])}


@router.get("/pillars")
async def pillars(ctx: WorkspaceContext = Depends(require("read"))):
    store = get_store()
    profile = await store.get_company_profile()
    posts = await store.list_posts()
    usage = planning_service.pillar_usage(profile, posts)
    upcoming = planning_service.rotate_pillars(profile, posts, 3) if usage else []
    return {"success": True, "data": {"pillars": usage, "next": upcoming}}


@router.get("/best-times")
async def best_times(
    timezone: str = Query("UTC", max_length=64), ctx: WorkspaceContext = Depends(require("read"))
):
    try:
        data = planning_service.best_times(await get_store().list_posts(), timezone)
    except ValueError as exc:
        raise bad_request(str(exc), "BAD_TIMEZONE") from exc
    return {"success": True, "data": data}

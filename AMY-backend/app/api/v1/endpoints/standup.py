"""Daily standup (H36): summary of the workspace's own records plus suggested next tasks."""

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import WorkspaceContext, require
from app.repositories import get_store
from app.services import standup_service

router = APIRouter(prefix="/standup", tags=["Standup"])


@router.get("")
async def standup(
    timezone: str | None = Query(None, max_length=64), ctx: WorkspaceContext = Depends(require("read"))
):
    store = get_store()
    data = standup_service.build(
        tasks=await store.list_tasks(limit=300, newest_first=True),
        posts=await store.list_posts(limit=500),
        scheduled=await store.list_scheduled_posts(limit=500),
        trend_scans=await store.list_trend_scans(limit=1),
        watches=await store.list_watches(),
        reports=await store.list_competitor_reports(limit=1),
        tz_name=timezone,
    )
    return {"success": True, "data": data}

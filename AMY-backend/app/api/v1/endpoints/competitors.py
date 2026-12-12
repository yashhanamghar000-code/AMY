"""Competitor research results and competitor watch (E23)."""

import time

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.dependencies import WorkspaceContext, limit_commands, require
from app.core.config import get_settings
from app.core.exceptions import bad_request, not_found
from app.orchestrator.task_manager import TaskManager
from app.repositories import get_store
from app.research.extractor import domain_of
from app.research.safety import UnsafeURLError, ensure_public_url, normalize_url
from app.services import audit_service, usage_service
from app.services.intelligence_service import MAX_WATCHES

router = APIRouter(prefix="/competitors", tags=["Competitors"])
task_manager = TaskManager()


class WatchRequest(BaseModel):
    name: str = Field("", max_length=80)
    url: str = Field(..., min_length=4, max_length=500)


def _public_watch(watch: dict) -> dict:
    return {
        "id": watch["id"],
        "name": watch.get("name", ""),
        "url": watch.get("url", ""),
        "last_checked_at": watch.get("last_checked_at"),
        "last_error": watch.get("last_error"),
        "items": len(watch.get("snapshot") or []),
    }


@router.get("")
async def list_competitors(ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": await get_store().list_competitors()}


@router.get("/watch")
async def list_watches(ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": [_public_watch(w) for w in await get_store().list_watches()]}


@router.post("/watch")
async def add_watch(payload: WatchRequest, ctx: WorkspaceContext = Depends(require("run_agents"))):
    store = get_store()
    if len(await store.list_watches()) >= MAX_WATCHES:
        raise bad_request(f"You can watch up to {MAX_WATCHES} pages.", "TOO_MANY_WATCHES")
    url = normalize_url(payload.url)
    try:
        if not get_settings().mock_mode:  # mock mode: no DNS lookups
            url = await ensure_public_url(url)
        elif not url.startswith(("http://", "https://")):
            raise UnsafeURLError("Only public http(s) addresses can be watched.")
    except UnsafeURLError as exc:
        raise bad_request(str(exc), "BAD_URL") from exc
    if any(w.get("url") == url for w in await store.list_watches()):
        raise bad_request("This page is already watched.", "DUPLICATE_WATCH")
    watch = await store.add_watch({
        "name": " ".join(payload.name.split()) or domain_of(url),
        "url": url,
        "snapshot": [],
        "checks": 0,
        "last_checked_at": None,
        "last_error": None,
        "created_at": time.time(),
    })
    await audit_service.record("competitor.watch_added", target=watch["id"])
    return {"success": True, "data": _public_watch(watch)}


@router.delete("/watch/{watch_id}")
async def delete_watch(watch_id: str, ctx: WorkspaceContext = Depends(require("run_agents"))):
    if not await get_store().delete_watch(watch_id):
        raise not_found("Watched page")
    return {"success": True, "data": {"id": watch_id, "deleted": True}}


@router.post("/watch/check", dependencies=[Depends(limit_commands)])
async def check_watches(ctx: WorkspaceContext = Depends(require("run_agents"))):
    if not await get_store().list_watches():
        raise bad_request("Add a competitor page to watch first.", "NO_WATCHES")
    await usage_service.consume(ctx.workspace_id, usage_service.AI_RUNS)
    task = await task_manager.create_task(command="Competitor watch: check watched pages",
                                          task_type="COMPETITOR_WATCH")
    await task_manager.start(task)
    return {"success": True, "data": {"task_id": task["id"], "status": "QUEUED"}}


@router.get("/reports")
async def list_reports(ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": await get_store().list_competitor_reports(limit=10)}

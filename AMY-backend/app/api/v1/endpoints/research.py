"""Research library (E26), source quality (E25) and trend radar (E24)."""

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.api.dependencies import WorkspaceContext, limit_commands, require
from app.core.exceptions import not_found
from app.orchestrator.task_manager import TaskManager
from app.repositories import get_store
from app.research.quality import annotate
from app.services import audit_service, usage_service

router = APIRouter(prefix="/research", tags=["Research"])
task_manager = TaskManager()


class ResearchUpdate(BaseModel):
    saved: bool | None = None
    title: str | None = Field(None, max_length=120)


def _sources(research: dict) -> list[dict]:
    result = research.get("result") or {}
    sources = result.get("sources") or []
    if sources and all(isinstance(s, dict) and s.get("quality") for s in sources):
        return sources
    return annotate(sources, research.get("evidence"))  # older reports: score on read


def _summary(research: dict, post_counts: dict[str, int]) -> dict:
    result = research.get("result") or {}
    sources = _sources(research)
    return {
        "id": research["id"],
        "topic": research.get("topic", ""),
        "title": research.get("title") or research.get("topic", ""),
        "summary": str(result.get("summary") or "")[:400],
        "sources": len(sources),
        "high_quality_sources": sum(1 for s in sources if (s.get("quality") or {}).get("label") == "high"),
        "saved": bool(research.get("saved")),
        "posts": post_counts.get(research["id"], 0),
        "created_at": research.get("created_at"),
    }


@router.get("")
async def list_research(
    q: str | None = Query(None, max_length=100),
    saved: bool | None = None,
    ctx: WorkspaceContext = Depends(require("read")),
):
    store = get_store()
    counts: dict[str, int] = {}
    for post in await store.list_posts():
        if post.get("research_id"):
            counts[str(post["research_id"])] = counts.get(str(post["research_id"]), 0) + 1
    items = [_summary(r, counts) for r in reversed(await store.list_research())]
    if saved is not None:
        items = [i for i in items if i["saved"] == saved]
    if q and q.strip():
        needle = q.strip().lower()
        items = [i for i in items if needle in f"{i['title']} {i['topic']} {i['summary']}".lower()]
    return {"success": True, "data": items}


@router.post("/trends", dependencies=[Depends(limit_commands)])
async def run_trend_radar(ctx: WorkspaceContext = Depends(require("run_agents"))):
    """Scan today's news for the company's industry and pillars, with post ideas."""

    await usage_service.consume(ctx.workspace_id, usage_service.AI_RUNS)
    task = await task_manager.create_task(command="Trend radar: post ideas from today's news",
                                          task_type="TREND_SCAN")
    await task_manager.start(task)
    return {"success": True, "data": {"task_id": task["id"], "status": "QUEUED"}}


@router.get("/trends")
async def list_trend_scans(ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": await get_store().list_trend_scans(limit=10)}


@router.get("/{research_id}")
async def get_research(research_id: str, ctx: WorkspaceContext = Depends(require("read"))):
    research = await get_store().get_research(research_id)
    if research is None:
        raise not_found("Research report")
    data = {k: v for k, v in research.items() if k != "evidence"}
    data["result"] = {**(research.get("result") or {}), "sources": _sources(research)}
    data["evidence_pages"] = len(research.get("evidence") or [])
    return {"success": True, "data": data}


@router.patch("/{research_id}")
async def update_research(
    research_id: str, payload: ResearchUpdate, ctx: WorkspaceContext = Depends(require("edit_posts"))
):
    changes = payload.model_dump(exclude_none=True)
    if "title" in changes:
        changes["title"] = " ".join(changes["title"].split())
    research = await get_store().update_research(research_id, **changes) if changes else \
        await get_store().get_research(research_id)
    if research is None:
        raise not_found("Research report")
    return {"success": True, "data": {"id": research_id, "saved": bool(research.get("saved")),
                                      "title": research.get("title") or research.get("topic", "")}}


@router.delete("/{research_id}")
async def delete_research(research_id: str, ctx: WorkspaceContext = Depends(require("edit_posts"))):
    if not await get_store().delete_research(research_id):
        raise not_found("Research report")
    await audit_service.record("research.deleted", target=research_id)
    return {"success": True, "data": {"id": research_id, "deleted": True}}

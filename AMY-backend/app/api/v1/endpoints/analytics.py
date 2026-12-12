"""Analytics from results recorded in AMY (Group F): dashboard, what works best, A/B poster tests."""

import time
from uuid import uuid4

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.api.dependencies import WorkspaceContext, require
from app.core.exceptions import bad_request, not_found
from app.repositories import get_store
from app.services import analytics_service, audit_service

router = APIRouter(prefix="/analytics", tags=["Analytics"])

MAX_EXPERIMENTS = 20
# Fields copied when a B version of a post is made (no picture, no results, no schedule).
COPY_FIELDS = (
    "topic",
    "title",
    "hook",
    "body",
    "cta",
    "hashtags",
    "keywords",
    "content_type",
    "visual_concept", "brand_id",
    "sources_used",
    "research_id",
    "pillar",
    "tone",
)


class ExperimentRequest(BaseModel):
    name: str = Field("", max_length=80)
    post_a: str = Field(..., min_length=1, max_length=64)
    post_b: str | None = Field(None, max_length=64)


async def _assets() -> dict[str, dict]:
    return {a["id"]: a for a in await get_store().list_assets(limit=500)}


@router.get("")
async def analytics(ctx: WorkspaceContext = Depends(require("read"))):
    store = get_store()
    return {
        "success": True,
        "data": {
            "posts": {
                status.lower(): await store.count("post", status)
                for status in ("DRAFT", "REVIEW", "APPROVED", "SCHEDULED", "PUBLISHED")
            },
            "tasks": await store.count("task"),
            "research_reports": await store.count("research"),
            "linkedin_metrics_available": False,
            "message": "LinkedIn's analytics API is not connected; results are typed in by your team.",
            "records": await store.list_analytics(),
        },
    }


@router.get("/overview")
async def overview(
    timezone: str | None = Query(None, max_length=64), ctx: WorkspaceContext = Depends(require("read"))
):
    posts = await get_store().list_posts(limit=500)
    return {"success": True, "data": analytics_service.overview(posts, await _assets(), timezone)}


@router.get("/insights")
async def insights(
    timezone: str | None = Query(None, max_length=64), ctx: WorkspaceContext = Depends(require("read"))
):
    posts = await get_store().list_posts(limit=500)
    return {"success": True, "data": analytics_service.insights(posts, await _assets(), timezone)}


async def _result(experiment: dict, assets: dict) -> dict:
    store = get_store()
    return analytics_service.experiment_result(
        experiment,
        await store.get_post(experiment["post_a"]),
        await store.get_post(experiment["post_b"]),
        assets,
    )


@router.get("/experiments")
async def list_experiments(ctx: WorkspaceContext = Depends(require("read"))):
    assets = await _assets()
    items = await get_store().list_experiments()
    items.sort(key=lambda e: -float(e.get("created_at") or 0))
    return {"success": True, "data": [await _result(e, assets) for e in items]}


@router.post("/experiments")
async def create_experiment(
    payload: ExperimentRequest, ctx: WorkspaceContext = Depends(require("edit_posts"))
):
    """Compare two posts that differ in their poster. Without ``post_b`` a copy of A is made
    (same text, no picture) so the team can give it a different poster."""

    store = get_store()
    if len(await store.list_experiments()) >= MAX_EXPERIMENTS:
        raise bad_request(
            f"You can keep up to {MAX_EXPERIMENTS} poster tests. Delete an old one first.",
            "TOO_MANY_EXPERIMENTS",
        )
    post_a = await store.get_post(payload.post_a)
    if post_a is None:
        raise not_found("Post")
    if payload.post_b:
        if payload.post_b == payload.post_a:
            raise bad_request("Pick two different posts.", "SAME_POST")
        post_b = await store.get_post(payload.post_b)
        if post_b is None:
            raise not_found("Post")
    else:
        post_b = await store.add_post(
            {
                "id": str(uuid4()),
                **{k: post_a[k] for k in COPY_FIELDS if k in post_a},
                "title": f"{post_a.get('title') or post_a.get('topic') or 'Post'} (B)"[:200],
                "status": "DRAFT",
                "variant_of": post_a["id"],
                "created_at": time.time(),
            }
        )
    experiment = await store.add_experiment(
        {
            "name": " ".join(payload.name.split())
            or f"Poster test: {post_a.get('title') or post_a.get('topic') or 'post'}"[:80],
            "post_a": post_a["id"],
            "post_b": post_b["id"],
            "created_at": time.time(),
        }
    )
    await audit_service.record("experiment.created", target=experiment["id"])
    return {"success": True, "data": await _result(experiment, await _assets())}


@router.delete("/experiments/{experiment_id}")
async def delete_experiment(experiment_id: str, ctx: WorkspaceContext = Depends(require("edit_posts"))):
    if not await get_store().delete_experiment(experiment_id):
        raise not_found("Poster test")
    await audit_service.record("experiment.deleted", target=experiment_id)
    return {"success": True, "data": {"id": experiment_id, "deleted": True}}

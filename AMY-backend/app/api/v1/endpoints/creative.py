"""Posters: options, generation (GPU, queued), re-render (instant), campaigns."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.agents.brand import load_profile
from app.api.dependencies import WorkspaceContext, limit_commands, require
from app.core.exceptions import bad_request, not_found
from app.orchestrator.task_manager import TaskManager
from app.repositories import get_store
from app.services import audit_service, usage_service
from app.services.image_service import rerender_poster
from app.services.poster.layouts import LAYOUT_LABELS, LAYOUTS, RATIOS, STYLE_LABELS, STYLES

router = APIRouter(prefix="/creative", tags=["Creative"])

task_manager = TaskManager()

RATIO_LABELS = {
    "1:1": "Square 1:1 (feed)",
    "4:5": "Portrait 4:5 (feed)",
    "1.91:1": "Landscape 1.91:1 (link)",
    "16:9": "Wide 16:9",
    "9:16": "Story 9:16",
}


class PosterFields(BaseModel):
    aspect_ratio: str | None = Field(None, max_length=10)
    layout: str | None = Field(None, max_length=30)
    style: str | None = Field(None, max_length=30)
    headline: str | None = Field(None, max_length=140)
    subtitle: str | None = Field(None, max_length=220)
    cta: str | None = Field(None, max_length=40)
    negative_prompt: str | None = Field(None, max_length=300)
    seed: int | None = Field(None, ge=0, le=2**31 - 1)


class CreativeRequest(PosterFields):
    post_id: str = ""
    image_brief: str | None = Field(None, max_length=600)


class RenderRequest(BaseModel):
    headline: str | None = Field(None, max_length=140)
    subtitle: str | None = Field(None, max_length=220)
    cta: str | None = Field(None, max_length=40)
    layout: str | None = Field(None, max_length=30)
    ratio: str | None = Field(None, max_length=10)


class CampaignRequest(PosterFields):
    topic: str = Field(..., min_length=2, max_length=300)
    urls: list[str] = Field(default_factory=list, max_length=5)
    include_company_site: bool = False


def _clean(payload: BaseModel, exclude: set[str] = frozenset()) -> dict:
    return {
        k: (v.strip() if isinstance(v, str) else v)
        for k, v in payload.model_dump(exclude_none=True).items()
        if k not in exclude and not (isinstance(v, str) and not v.strip())
    }


@router.get("")
async def list_assets(ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": await get_store().list_assets()}


@router.get("/options")
async def options(ctx: WorkspaceContext = Depends(require("read"))):
    return {
        "success": True,
        "data": {
            "ratios": [{"id": k, "label": RATIO_LABELS[k], "size": RATIOS[k]} for k in RATIOS],
            "layouts": [
                {"id": k, "label": LAYOUT_LABELS.get(k, k), "description": v} for k, v in LAYOUTS.items()
            ],
            "styles": [{"id": k, "label": STYLE_LABELS.get(k, k.capitalize())} for k in STYLES],
        },
    }


@router.post("/generate", dependencies=[Depends(limit_commands)])
async def generate_creative(payload: CreativeRequest, ctx: WorkspaceContext = Depends(require("run_agents"))):
    post_id = payload.post_id.strip()
    if not post_id:
        raise bad_request("post_id is required.")
    if await get_store().get_post(post_id) is None:
        raise not_found("Post")
    await usage_service.consume(ctx.workspace_id, usage_service.AI_RUNS)
    task = await task_manager.create_task(
        command=f"Create an image for post {post_id}",
        task_type="CREATIVE_GENERATION",
        agent="creative",
        input={"post_id": post_id, **_clean(payload, {"post_id"})},
    )
    await task_manager.start(task)
    return {"success": True, "data": {"task_id": task["id"], "status": "QUEUED"}}


@router.post("/posters/{asset_id}/render")
async def render_poster(
    asset_id: str,
    payload: RenderRequest,
    ctx: WorkspaceContext = Depends(require("edit_posts")),
):
    """Change text, layout or ratio without generating a new image."""

    asset = await get_store().get_asset(asset_id)
    if asset is None or asset.get("asset_type") != "poster":
        raise not_found("Poster")
    try:
        new_asset = await rerender_poster(asset, await load_profile(), _clean(payload))
    except ValueError as exc:
        raise bad_request(str(exc), "NO_BACKGROUND") from exc
    await audit_service.record("poster.rendered", details={"asset_id": new_asset["id"]})
    return {"success": True, "data": new_asset}


@router.post("/campaigns", dependencies=[Depends(limit_commands)])
async def start_campaign(payload: CampaignRequest, ctx: WorkspaceContext = Depends(require("run_agents"))):
    """Research -> post -> poster in one task (progress over the WebSocket)."""

    await usage_service.consume(ctx.workspace_id, usage_service.AI_RUNS)
    data = _clean(payload)
    data["urls"] = [u.strip() for u in payload.urls if u and u.strip()][:5]
    task = await task_manager.create_task(
        command=f"Campaign: {payload.topic.strip()}",
        task_type="CAMPAIGN",
        input=data,
    )
    await task_manager.start(task)
    return {"success": True, "data": {"task_id": task["id"], "status": "QUEUED"}}

"""Posters: options, generation (GPU, queued), re-render (instant), campaigns."""

import asyncio
import io
from typing import Literal

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.agents.brand import load_profile
from app.api.dependencies import WorkspaceContext, limit_commands, require
from app.core.exceptions import bad_request, not_found
from app.orchestrator.task_manager import TaskManager
from app.repositories import get_store
from app.services import audit_service, usage_service
from app.services.image_service import (
    PosterOptions,
    brand_background,
    brand_colors,
    create_poster,
    poster_needs_model,
    rerender_poster,
    save_photo,
)
from app.services.poster.figures import find_figures
from app.services.poster.layouts import (
    LAYOUT_LABELS,
    LAYOUTS,
    RATIOS,
    STYLE_LABELS,
    STYLES,
    TEMPLATES,
)
from app.services.poster.poster_composer import PosterSpec, render_png

router = APIRouter(prefix="/creative", tags=["Creative"])

task_manager = TaskManager()

RATIO_LABELS = {
    "1:1": "Square 1:1 (feed)",
    "4:5": "Portrait 4:5 (feed)",
    "1.91:1": "Landscape 1.91:1 (link)",
    "16:9": "Wide 16:9",
    "9:16": "Story 9:16",
}


class ChartItem(BaseModel):
    label: str = Field(..., min_length=1, max_length=40)
    value: float = Field(..., ge=0, le=1e12)


class TemplateFields(BaseModel):
    template: str | None = Field(None, max_length=30)
    badge: str | None = Field(None, max_length=40)
    source: str | None = Field(None, max_length=120)
    chart: list[ChartItem] | None = Field(None, max_length=6)
    chart_unit: str | None = Field(None, max_length=12)


class PosterFields(TemplateFields):
    background: Literal["ai", "brand", "photo"] | None = None
    background_asset_id: str | None = Field(None, max_length=64)
    quality: Literal["fast", "high"] | None = None
    aspect_ratio: str | None = Field(None, max_length=10)
    layout: str | None = Field(None, max_length=30)
    style: str | None = Field(None, max_length=30)
    headline: str | None = Field(None, max_length=140)
    subtitle: str | None = Field(None, max_length=220)
    cta: str | None = Field(None, max_length=40)
    negative_prompt: str | None = Field(None, max_length=300)
    seed: int | None = Field(None, ge=0, le=2**31 - 1)
    #: what the picture should show (AI background); empty = written from the post's topic
    image_brief: str | None = Field(None, max_length=600)


class CreativeRequest(PosterFields):
    post_id: str = ""


class RenderRequest(TemplateFields):
    headline: str | None = Field(None, max_length=140)
    subtitle: str | None = Field(None, max_length=220)
    cta: str | None = Field(None, max_length=40)
    layout: str | None = Field(None, max_length=30)
    ratio: str | None = Field(None, max_length=10)


class ComposeRequest(PosterFields):
    """Instant poster on a brand-colour or uploaded-photo background (no GPU)."""

    post_id: str = Field(..., min_length=1, max_length=64)


class EditRequest(BaseModel):
    instruction: str = Field(..., min_length=3, max_length=300)
    strength: float = Field(0.55, ge=0.3, le=0.8)


class CampaignRequest(PosterFields):
    topic: str = Field(..., min_length=2, max_length=300)
    urls: list[str] = Field(default_factory=list, max_length=5)
    include_company_site: bool = False


def _clean(payload: BaseModel, exclude: set[str] = frozenset()) -> dict:
    data = {
        k: (v.strip() if isinstance(v, str) else v)
        for k, v in payload.model_dump(exclude_none=True).items()
        if k not in exclude and not (isinstance(v, str) and not v.strip())
    }
    if "template" in data and data["template"] not in TEMPLATES:
        raise bad_request("Unknown poster template.", "BAD_TEMPLATE")
    return data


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
            "templates": _templates(),
            "backgrounds": [
                {"id": "ai", "label": "AI image"},
                {"id": "brand", "label": "Brand colours (instant)"},
                {"id": "photo", "label": "My photo"},
            ],
            "qualities": [
                {"id": "fast", "label": "Fast"},
                {"id": "high", "label": "High quality (slower, needs the quality model)"},
            ],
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


def _templates() -> list[dict]:
    return [
        {
            "id": tid,
            "label": t["label"],
            "description": t["description"],
            "layout": t["layout"],
            "style": t["style"],
            "background": t["background"],
            "badge": t.get("badge", ""),
            "fields": t["fields"],
            "sample": t["sample"],
        }
        for tid, t in TEMPLATES.items()
    ]


@router.get("/templates/{template_id}/preview")
async def template_preview(template_id: str, ctx: WorkspaceContext = Depends(require("read"))):
    """Small PNG of a template with sample text in this workspace's brand colours."""

    template = TEMPLATES.get(template_id)
    if template is None:
        raise not_found("Template")
    profile = await load_profile()
    primary, accent = brand_colors(profile)
    sample = template["sample"]

    def render() -> bytes:
        spec = PosterSpec(
            headline=sample.get("headline", ""), subtitle=sample.get("subtitle", ""),
            cta=sample.get("cta", ""), badge=sample.get("badge", ""), source=sample.get("source", ""),
            chart=sample.get("chart", []), chart_unit=sample.get("chart_unit", ""),
            brand_name=str(profile.get("company_name") or ""), primary_color=primary,
            accent_color=accent, layout=template["layout"], ratio="1:1",
        )
        background = brand_background(accent, primary) if template["background"] == "ai" else \
            brand_background(primary, accent)
        image = render_png(background, spec).resize((360, 360))
        out = io.BytesIO()
        image.save(out, "PNG", optimize=True)
        return out.getvalue()

    return Response(await asyncio.to_thread(render), media_type="image/png",
                    headers={"Cache-Control": "private, max-age=300"})


@router.get("/figures")
async def research_figures(
    post_id: str | None = Query(None, max_length=64), ctx: WorkspaceContext = Depends(require("read"))
):
    """Numbers found word-for-word in the pages research read (for stat/chart posters)."""

    store = get_store()
    research = None
    if post_id:
        post = await store.get_post(post_id)
        if post is None:
            raise not_found("Post")
        if post.get("research_id"):
            research = await store.get_research(str(post["research_id"]))
    if research is None:
        latest = await store.list_research(limit=1)
        research = latest[-1] if latest else None
    evidence = (research or {}).get("evidence") or []
    return {
        "success": True,
        "data": {
            "research_topic": (research or {}).get("topic"),
            "figures": find_figures(evidence),
            "note": "Only numbers that appear word for word in the sources are listed."
            if evidence else "No research text is available. Run research first or type your own numbers.",
        },
    }


MAX_PHOTO_UPLOAD = 8_000_000


@router.post("/photos")
async def upload_photo(
    file: UploadFile = File(...),
    post_id: str | None = Query(None, max_length=64),
    ctx: WorkspaceContext = Depends(require("edit_posts")),
):
    """A photo to use as a poster background (JPG/PNG/WebP, max 8 MB, re-encoded)."""

    data = await file.read(MAX_PHOTO_UPLOAD + 1)
    try:
        asset = await save_photo(data, post_id)
    except ValueError as exc:
        raise bad_request(str(exc), "BAD_PHOTO") from exc
    await audit_service.record("photo.uploaded", details={"asset_id": asset["id"]})
    from app.api.v1.endpoints.assets import public_asset

    return {"success": True, "data": public_asset(asset)}


@router.post("/posters")
async def compose_poster(payload: ComposeRequest, ctx: WorkspaceContext = Depends(require("edit_posts"))):
    """Poster on a brand-colour or uploaded-photo background, right away (no image model)."""

    post = await get_store().get_post(payload.post_id)
    if post is None:
        raise not_found("Post")
    data = _clean(payload, {"post_id"})
    if data.get("background", "brand") == "ai":
        raise bad_request("AI images are generated as a task: use /creative/generate.", "USE_GENERATE")
    data.setdefault("background", "photo" if data.get("background_asset_id") else "brand")
    if data["background"] == "photo" and not data.get("background_asset_id"):
        raise bad_request("Upload a photo first.", "PHOTO_REQUIRED")
    options = PosterOptions(
        ratio=data.get("aspect_ratio") or "", layout=data.get("layout") or "", style=data.get("style") or "",
        headline=data.get("headline"), subtitle=data.get("subtitle"), cta=data.get("cta"),
        template=data.get("template"), badge=data.get("badge"), source=data.get("source"),
        chart=data.get("chart"), chart_unit=data.get("chart_unit"), background=data["background"],
        background_asset_id=data.get("background_asset_id"),
    )
    if poster_needs_model(options):
        await usage_service.consume(ctx.workspace_id, usage_service.AI_RUNS)
    try:
        asset = await create_poster(post, await load_profile(), options)
    except ValueError as exc:
        raise bad_request(str(exc), "BAD_BACKGROUND") from exc
    await audit_service.record("poster.composed", target=payload.post_id, details={"asset_id": asset["id"]})
    return {"success": True, "data": asset}


@router.post("/posters/{asset_id}/edit", dependencies=[Depends(limit_commands)])
async def edit_poster_image(
    asset_id: str, payload: EditRequest, ctx: WorkspaceContext = Depends(require("run_agents"))
):
    """Change the picture with words ("make it an evening scene"); texts stay. GPU task."""

    asset = await get_store().get_asset(asset_id)
    if asset is None or asset.get("asset_type") != "poster":
        raise not_found("Poster")
    if (asset.get("poster") or {}).get("background") == "brand" or not asset.get("background_asset_id"):
        raise bad_request("This poster has no picture to edit.", "NO_PICTURE")
    await usage_service.consume(ctx.workspace_id, usage_service.AI_RUNS)
    task = await task_manager.create_task(
        command=f"Edit the poster picture: {payload.instruction.strip()[:80]}",
        task_type="CREATIVE_GENERATION",
        agent="creative",
        input={
            "post_id": asset.get("post_id") or "",
            "edit_asset_id": asset_id,
            "instruction": payload.instruction.strip(),
            "strength": payload.strength,
        },
    )
    await task_manager.start(task)
    return {"success": True, "data": {"task_id": task["id"], "status": "QUEUED"}}

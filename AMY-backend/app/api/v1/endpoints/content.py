import time
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.agents.brand import load_profile
from app.api.dependencies import WorkspaceContext, limit_commands, require
from app.core.config import get_settings
from app.core.exceptions import bad_request, not_found
from app.core.tenancy import current_brand_id
from app.orchestrator.task_manager import TaskManager
from app.repositories import get_store
from app.services import audit_service, planning_service, usage_service, writing_service
from app.services.approval_service import approval_service
from app.services.image_service import create_carousel

router = APIRouter(prefix="/content", tags=["Content"])

task_manager = TaskManager()


Tone = Literal["professional", "friendly", "bold", "storytelling"]


class GenerateRequest(BaseModel):
    topic: str = Field(default="", max_length=1000)
    tone: Tone | None = None
    # Write from a saved research report (research library).
    research_id: str | None = Field(default=None, max_length=64)


class ToneRequest(BaseModel):
    tone: Tone | None = None


class HashtagRequest(BaseModel):
    tags: list[str] | None = Field(default=None, max_length=30)


class CarouselRequest(BaseModel):
    slides: int = Field(default=6, ge=5, le=8)


class RepurposeRequest(BaseModel):
    url: str | None = Field(default=None, max_length=2000)
    text: str | None = Field(default=None, max_length=20000)
    title: str | None = Field(default=None, max_length=300)
    count: int = Field(default=3, ge=1, le=5)


class PostEdit(BaseModel):
    title: str | None = Field(default=None, max_length=300)
    hook: str | None = Field(default=None, max_length=1000)
    body: str | None = Field(default=None, max_length=5000)
    cta: str | None = Field(default=None, max_length=500)
    hashtags: list[str] | None = None
    keywords: list[str] | None = None
    visual_concept: str | None = Field(default=None, max_length=1000)


class RejectRequest(BaseModel):
    reason: str = Field(default="", max_length=500)


@router.get("")
async def list_content(
    status: str | None = None, brand: str | None = None, ctx: WorkspaceContext = Depends(require("read"))
):
    posts = await get_store().list_posts(status=status)
    if brand is not None:  # "" = posts without a brand
        posts = [p for p in posts if (p.get("brand_id") or "") == brand]
    return {"success": True, "data": posts}


@router.get("/tools/options")
async def writing_options(ctx: WorkspaceContext = Depends(require("read"))):
    return {
        "success": True,
        "data": {
            "tones": [{"id": k, "label": k.capitalize(), "description": v.split(": ", 1)[1]}
                      for k, v in writing_service.TONES.items()],
            "variation_styles": [{"id": k, "label": v.split(":")[0]}
                                 for k, v in writing_service.VARIATION_STYLES.items()],
        },
    }


async def _post_or_404(post_id: str) -> dict:
    post = await get_store().get_post(post_id)
    if post is None:
        raise not_found("Post")
    return post


@router.post("/repurpose", dependencies=[Depends(limit_commands)])
async def repurpose_article(
    payload: RepurposeRequest, ctx: WorkspaceContext = Depends(require("run_agents"))
):
    """Turn an article (web address or pasted text) into several draft posts."""

    url = (payload.url or "").strip()
    text = (payload.text or "").strip()
    if not url and len(text) < 200:
        raise bad_request("Give a web address or paste at least 200 characters of text.", "SOURCE_REQUIRED")
    await usage_service.consume(ctx.workspace_id, usage_service.AI_RUNS)
    article = {"title": (payload.title or "").strip(), "text": text, "url": url}
    if url and not text:
        article = await _read_article(url)
    drafts = await writing_service.repurpose(article, await load_profile(), payload.count)
    if not drafts:
        raise bad_request("No posts could be written from this source.", "NOTHING_WRITTEN")
    store = get_store()
    posts = []
    for draft in drafts:
        posts.append(await store.add_post({
            "id": str(uuid4()),
            "task_id": None,
            "brand_id": current_brand_id(),
            "topic": article["title"] or draft["title"],
            "status": "DRAFT",
            "content_type": "linkedin_post",
            "title": draft["title"],
            "hook": draft["hook"],
            "body": draft["body"],
            "cta": draft["cta"],
            "hashtags": draft["hashtags"],
            "keywords": [],
            "visual_concept": "",
            "sources_used": [article["url"]] if article.get("url") else [],
            "angle": draft["angle"],
            "created_at": time.time(),
        }))
    await audit_service.record("content.repurposed", details={"posts": len(posts), "from_url": bool(url)})
    return {"success": True, "data": posts}


async def _read_article(url: str) -> dict[str, str]:
    from app.research.extractor import domain_of, extract
    from app.research.fetcher import FetchError, fetch_html
    from app.research.safety import normalize_url

    url = normalize_url(url)
    if not url.startswith(("http://", "https://")) or "@" in url.split("/")[2]:
        raise bad_request("That web address cannot be used.", "BAD_URL")
    if get_settings().mock_mode:  # no web access in mock mode
        domain = domain_of(url)
        return {
            "title": f"Article on {domain}",
            "text": (
                f"This is a sample article from {domain} used in mock mode. Retail teams that review "
                "demand weekly react faster to changes. Small pilots make new tools easier to adopt. "
                "Sharing results openly builds trust with customers and partners."
            ),
            "url": url,
        }
    try:
        # fetch_html runs the SSRF guard (public addresses only) on every hop
        final_url, html = await fetch_html(url)
    except FetchError as exc:
        raise bad_request(
            "The page could not be read. Paste the article text instead.", "FETCH_FAILED"
        ) from exc
    page = extract(html, final_url, max_chars=8000)
    if len(page.text) < 200:
        raise bad_request("The page has too little readable text. Paste the article text instead.",
                          "FETCH_FAILED")
    return {"title": page.title, "text": page.text, "url": final_url}


@router.post("/{post_id}/variations", dependencies=[Depends(limit_commands)])
async def post_variations(
    post_id: str, payload: ToneRequest, ctx: WorkspaceContext = Depends(require("run_agents"))
):
    post = await _post_or_404(post_id)
    await usage_service.consume(ctx.workspace_id, usage_service.AI_RUNS)
    data = await writing_service.variations(post, await load_profile(), payload.tone)
    return {"success": True, "data": data}


@router.post("/{post_id}/rewrite", dependencies=[Depends(limit_commands)])
async def rewrite_post(
    post_id: str, payload: ToneRequest, ctx: WorkspaceContext = Depends(require("run_agents"))
):
    if not payload.tone:
        raise bad_request("Choose a tone.", "TONE_REQUIRED")
    post = await _post_or_404(post_id)
    await usage_service.consume(ctx.workspace_id, usage_service.AI_RUNS)
    data = await writing_service.rewrite_tone(post, await load_profile(), payload.tone)
    return {"success": True, "data": data}


@router.post("/{post_id}/hooks", dependencies=[Depends(limit_commands)])
async def post_hooks(post_id: str, ctx: WorkspaceContext = Depends(require("run_agents"))):
    post = await _post_or_404(post_id)
    await usage_service.consume(ctx.workspace_id, usage_service.AI_RUNS)
    return {"success": True, "data": await writing_service.hooks(post, await load_profile())}


@router.post("/{post_id}/hashtags/score")
async def score_hashtags(
    post_id: str, payload: HashtagRequest, ctx: WorkspaceContext = Depends(require("read"))
):
    """Rule-based (no AI, no reach data): relevance to the post and the brand."""

    post = await _post_or_404(post_id)
    return {"success": True, "data": writing_service.score_hashtags(post, await load_profile(), payload.tags)}


@router.post("/{post_id}/carousel", dependencies=[Depends(limit_commands)])
async def post_carousel(
    post_id: str, payload: CarouselRequest, ctx: WorkspaceContext = Depends(require("run_agents"))
):
    post = await _post_or_404(post_id)
    await usage_service.consume(ctx.workspace_id, usage_service.AI_RUNS)
    profile = await load_profile()
    slides = await writing_service.carousel_slides(post, profile, payload.slides)
    asset = await create_carousel(post, profile, slides)
    await get_store().update_post(post_id, carousel_asset_id=asset["id"])
    await audit_service.record("carousel.created", target=post_id, details={"pages": asset["pages"]})
    from app.api.v1.endpoints.assets import public_asset

    return {"success": True, "data": public_asset(asset)}


@router.get("/{post_id}")
async def get_content(post_id: str, ctx: WorkspaceContext = Depends(require("read"))):
    post = await get_store().get_post(post_id)
    if post is None:
        raise not_found("Post")
    return {"success": True, "data": post}


@router.post("/generate", dependencies=[Depends(limit_commands)])
async def generate_content(payload: GenerateRequest, ctx: WorkspaceContext = Depends(require("run_agents"))):
    topic = payload.topic.strip()
    research = None
    if payload.research_id:
        research = await get_store().get_research(payload.research_id)
        if research is None:
            raise not_found("Research report")
        topic = topic or str(research.get("topic") or "")
    if not topic:
        raise bad_request("Topic is required.", "TOPIC_REQUIRED")
    await usage_service.consume(ctx.workspace_id, usage_service.AI_RUNS)
    task = await task_manager.create_task(
        command=f"Create a LinkedIn post about {topic}",
        task_type="CONTENT_GENERATION",
        agent="content",
        input={
            "topic": topic,
            **({"tone": payload.tone} if payload.tone else {}),
            **({"research_id": research["id"]} if research else {}),
        },
    )
    await task_manager.start(task)
    return {"success": True, "data": {"task_id": task["id"], "status": "QUEUED"}}


@router.patch("/{post_id}")
async def edit_post(post_id: str, payload: PostEdit, ctx: WorkspaceContext = Depends(require("edit_posts"))):
    post = await approval_service.edit(post_id, payload.model_dump(exclude_none=True))
    await audit_service.record("post.edited", target=post_id)
    return {"success": True, "data": post}


@router.delete("/{post_id}")
async def delete_post(post_id: str, ctx: WorkspaceContext = Depends(require("edit_posts"))):
    await approval_service.delete(post_id)
    store = get_store()
    for comment in await store.list_comments():
        if comment.get("post_id") == post_id:
            await store.delete_comment(comment["id"])
    await audit_service.record("post.deleted", target=post_id)
    return {"success": True, "data": {"deleted": post_id}}


class MetricsRequest(BaseModel):
    reactions: int = Field(0, ge=0, le=10_000_000)
    comments: int = Field(0, ge=0, le=10_000_000)
    reposts: int = Field(0, ge=0, le=10_000_000)
    impressions: int | None = Field(None, ge=0, le=1_000_000_000)


@router.post("/{post_id}/metrics")
async def record_metrics(
    post_id: str, payload: MetricsRequest, ctx: WorkspaceContext = Depends(require("edit_posts"))
):
    """Results of a published post, typed in from LinkedIn (used for posting-time guidance)."""

    store = get_store()
    post = await store.get_post(post_id)
    if post is None:
        raise not_found("Post")
    if post.get("status") != "PUBLISHED":
        raise bad_request("Results can be recorded for published posts only.", "NOT_PUBLISHED")
    metrics = planning_service.clean_metrics(payload.model_dump())
    updated = await store.update_post(post_id, metrics=metrics)
    await store.add_analytics({"post_id": post_id, "type": "manual_metrics", **metrics})
    await audit_service.record("post.metrics", target=post_id)
    return {"success": True, "data": updated}


@router.post("/{post_id}/review")
async def submit_for_review(post_id: str, ctx: WorkspaceContext = Depends(require("edit_posts"))):
    return {"success": True, "data": await approval_service.submit_for_review(post_id)}


@router.post("/{post_id}/approve")
async def approve_post(post_id: str, ctx: WorkspaceContext = Depends(require("approve_posts"))):
    post = await approval_service.approve(post_id, approved_by=ctx.user.id)
    await audit_service.record("post.approved", target=post_id)
    return {"success": True, "data": post}


@router.post("/{post_id}/reject")
async def reject_post(
    post_id: str, payload: RejectRequest, ctx: WorkspaceContext = Depends(require("approve_posts"))
):
    post = await approval_service.reject(post_id, payload.reason)
    await audit_service.record("post.rejected", target=post_id)
    return {"success": True, "data": post}

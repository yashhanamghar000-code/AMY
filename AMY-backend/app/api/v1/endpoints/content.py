from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.dependencies import WorkspaceContext, limit_commands, require
from app.core.exceptions import bad_request, not_found
from app.orchestrator.task_manager import TaskManager
from app.repositories import get_store
from app.services import audit_service, usage_service
from app.services.approval_service import approval_service

router = APIRouter(prefix="/content", tags=["Content"])

task_manager = TaskManager()


class GenerateRequest(BaseModel):
    topic: str = Field(default="", max_length=1000)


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
async def list_content(status: str | None = None, ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": await get_store().list_posts(status=status)}


@router.get("/{post_id}")
async def get_content(post_id: str, ctx: WorkspaceContext = Depends(require("read"))):
    post = await get_store().get_post(post_id)
    if post is None:
        raise not_found("Post")
    return {"success": True, "data": post}


@router.post("/generate", dependencies=[Depends(limit_commands)])
async def generate_content(payload: GenerateRequest, ctx: WorkspaceContext = Depends(require("run_agents"))):
    topic = payload.topic.strip()
    if not topic:
        raise bad_request("Topic is required.", "TOPIC_REQUIRED")
    await usage_service.consume(ctx.workspace_id, usage_service.AI_RUNS)
    task = await task_manager.create_task(
        command=f"Create a LinkedIn post about {topic}",
        task_type="CONTENT_GENERATION",
        agent="content",
        input={"topic": topic},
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
    await audit_service.record("post.deleted", target=post_id)
    return {"success": True, "data": {"deleted": post_id}}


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

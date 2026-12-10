from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.dependencies import WorkspaceContext, limit_commands, require
from app.core.exceptions import bad_request, not_found
from app.orchestrator.task_manager import TaskManager
from app.repositories import get_store
from app.services import usage_service

router = APIRouter(prefix="/creative", tags=["Creative"])

task_manager = TaskManager()


class CreativeRequest(BaseModel):
    post_id: str = ""


@router.get("")
async def list_assets(ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": await get_store().list_assets()}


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
        input={"post_id": post_id},
    )
    await task_manager.start(task)
    return {"success": True, "data": {"task_id": task["id"], "status": "QUEUED"}}

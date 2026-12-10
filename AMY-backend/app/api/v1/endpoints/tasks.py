from fastapi import APIRouter, Depends

from app.api.dependencies import WorkspaceContext, require
from app.core.exceptions import not_found
from app.orchestrator.task_manager import TaskManager

router = APIRouter(prefix="/tasks", tags=["Tasks"])

task_manager = TaskManager()


@router.get("")
async def list_tasks(limit: int = 100, ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": await task_manager.list_tasks(limit=max(1, min(limit, 500)))}


@router.get("/{task_id}")
async def get_task(task_id: str, ctx: WorkspaceContext = Depends(require("read"))):
    task = await task_manager.get_task(task_id)
    if task is None:
        raise not_found("Task")
    return {"success": True, "data": task}


@router.post("/{task_id}/cancel")
async def cancel_task(task_id: str, ctx: WorkspaceContext = Depends(require("run_agents"))):
    task = await task_manager.cancel_task(task_id)
    if task is None:
        raise not_found("Task")
    return {"success": True, "data": task}

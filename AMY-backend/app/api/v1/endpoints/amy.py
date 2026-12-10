from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.dependencies import WorkspaceContext, limit_commands, require
from app.core.exceptions import bad_request
from app.orchestrator.executor import intent_uses_ai
from app.orchestrator.router import CommandRouter
from app.orchestrator.task_manager import TaskManager
from app.services import usage_service

router = APIRouter(prefix="/amy", tags=["AMY"])

command_router = CommandRouter()
task_manager = TaskManager()

MAX_COMMAND_LENGTH = 2000


class CommandRequest(BaseModel):
    message: str = Field(default="", max_length=MAX_COMMAND_LENGTH)


@router.post("/command", dependencies=[Depends(limit_commands)])
async def command(payload: CommandRequest, ctx: WorkspaceContext = Depends(require("run_agents"))):
    message = payload.message.strip()
    if not message:
        raise bad_request("Command cannot be empty.", "EMPTY_COMMAND")

    intent = command_router.classify(message)
    if intent_uses_ai(intent):
        await usage_service.consume(ctx.workspace_id, usage_service.AI_RUNS)

    task = await task_manager.create_task(command=message, task_type=intent)
    await task_manager.start(task)

    return {
        "success": True,
        "data": {
            "task_id": task["id"],
            "intent": intent,
            "status": "QUEUED",
            "message": "AMY received your command and started the task.",
        },
    }

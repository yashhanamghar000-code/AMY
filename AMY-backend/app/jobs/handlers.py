"""Registered background job handlers."""

from typing import Any

from app.jobs import handler


@handler("execute_task")
async def execute_task(payload: dict[str, Any]) -> None:
    from app.orchestrator.executor import TaskExecutor

    await TaskExecutor().execute(payload["task_id"])

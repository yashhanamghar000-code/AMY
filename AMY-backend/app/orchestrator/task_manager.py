"""Task lifecycle for the current workspace (create, start, cancel)."""

from typing import Any

from app import events, jobs
from app.repositories import get_store
from app.tasks.task_states import TaskStatus

TERMINAL_STATUSES = {
    TaskStatus.COMPLETED.value,
    TaskStatus.FAILED.value,
    TaskStatus.CANCELLED.value,
}

ACTIVE_STATUSES = {"CREATED", "QUEUED", "RUNNING"}


class TaskManager:
    async def create_task(
        self,
        command: str,
        task_type: str = "GENERAL",
        priority: str = "normal",
        **extra: Any,
    ) -> dict[str, Any]:
        from app.core.tenancy import current_brand_id, current_user_id

        store = get_store()
        task = await store.create_task(
            command=command,
            task_type=task_type,
            priority=priority,
            created_by=current_user_id(),
        )
        if current_brand_id():
            extra = {"brand_id": current_brand_id(), **extra}
        if extra:
            task = await store.update_task(task["id"], **extra) or task
        return task

    async def start(self, task: dict[str, Any]) -> None:
        """Queue the task for background execution."""

        await get_store().update_task_if(task["id"], {"CREATED"}, status="QUEUED")
        await events.publish(
            {
                "type": "task.created",
                "task_id": task["id"],
                "intent": task.get("task_type"),
                "command": task.get("command"),
            }
        )
        await jobs.enqueue("execute_task", {"task_id": task["id"]})

    async def get_task(self, task_id: str) -> dict[str, Any] | None:
        return await get_store().get_task(task_id)

    async def list_tasks(self, limit: int = 100) -> list[dict[str, Any]]:
        return await get_store().list_tasks(limit=limit)

    async def update_task(self, task_id: str, **updates: Any) -> dict[str, Any] | None:
        return await get_store().update_task(task_id, **updates)

    async def cancel_task(self, task_id: str) -> dict[str, Any] | None:
        store = get_store()
        task = await store.get_task(task_id)
        if task is None:
            return None
        # Never overwrite the outcome of a finished task.
        if task.get("status") in TERMINAL_STATUSES:
            return task
        updated = await store.update_task_if(
            task_id, ACTIVE_STATUSES, status=TaskStatus.CANCELLED.value
        )
        await jobs.cancel(task_id)
        if updated is not None:
            await events.publish({"type": "task.cancelled", "task_id": task_id})
            return updated
        return await store.get_task(task_id)

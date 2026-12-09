import asyncio
from typing import Any

from app.repositories.in_memory_store import store
from app.tasks.task_states import TaskStatus


TERMINAL_STATUSES = {
    TaskStatus.COMPLETED.value,
    TaskStatus.FAILED.value,
    TaskStatus.CANCELLED.value,
}

# Background asyncio jobs by task id (shared by every TaskManager
# instance, like the store itself).
_RUNNING_JOBS: dict[str, asyncio.Task] = {}


class TaskManager:

    def register_job(
        self,
        task_id: str,
        job: asyncio.Task,
    ) -> None:

        _RUNNING_JOBS[task_id] = job

        job.add_done_callback(
            lambda _job: _RUNNING_JOBS.pop(
                task_id,
                None,
            )
        )

    def create_task(
        self,
        command: str,
        task_type: str = "GENERAL",
        priority: str = "normal",
    ) -> dict[str, Any]:

        return store.create_task(
            command=command,
            task_type=task_type,
            priority=priority,
        )

    def get_task(
        self,
        task_id: str,
    ) -> dict[str, Any] | None:

        return store.get_task(task_id)

    def list_tasks(self) -> list[dict[str, Any]]:
        return store.list_tasks()

    def update_task(
        self,
        task_id: str,
        **updates: Any,
    ) -> dict[str, Any] | None:

        return store.update_task(
            task_id,
            **updates,
        )

    def cancel_task(
        self,
        task_id: str,
    ) -> dict[str, Any] | None:

        task = store.get_task(task_id)

        if task is None:
            return None

        # Never overwrite the outcome of a finished task.
        if task.get("status") in TERMINAL_STATUSES:
            return task

        job = _RUNNING_JOBS.get(task_id)

        if job is not None and not job.done():
            job.cancel()

        return store.update_task(
            task_id,
            status=TaskStatus.CANCELLED.value,
        )
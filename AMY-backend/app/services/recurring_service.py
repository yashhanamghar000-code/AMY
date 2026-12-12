"""
Recurring tasks: a command or a content plan that runs daily / weekly / monthly.

Each rule is a ``recurring`` record whose ``due_at`` mirrors ``next_run_at``.
The scheduler loop claims due rules atomically (one worker per run), moves
``next_run_at`` forward, then starts a normal task in the rule's workspace.
Publishing or scheduling commands are refused: AMY never publishes on its own.
"""

import logging
import time
from datetime import datetime, timezone
from typing import Any

from app.core.tenancy import current_brand_id, current_workspace_id, tenant
from app.orchestrator.executor import intent_uses_ai
from app.orchestrator.router import CommandRouter
from app.orchestrator.task_manager import TaskManager
from app.repositories import get_store
from app.repositories.workspace_store import claim_due_recurring
from app.services import notification_service, planning_service, usage_service

logger = logging.getLogger(__name__)

ACTIONS = ("command", "content_plan", "trend_scan", "competitor_watch")
FIXED_ACTIONS = {
    "trend_scan": ("TREND_SCAN", "Trend radar: post ideas from today's news"),
    "competitor_watch": ("COMPETITOR_WATCH", "Competitor watch: check watched pages"),
}
BLOCKED_INTENTS = {"LINKEDIN_PUBLISH", "LINKEDIN_SCHEDULE"}
MAX_RULES = 20

_router = CommandRouter()
_tasks = TaskManager()


def validate(data: dict[str, Any]) -> dict[str, Any]:
    """Clean a rule; raises ValueError with a message for the user."""

    action = data.get("action") or "command"
    if action not in ACTIONS:
        raise ValueError("Unknown action.")
    frequency = data.get("frequency") or "weekly"
    if frequency not in planning_service.FREQUENCIES:
        raise ValueError("Choose daily, weekly or monthly.")
    planning_service.parse_time(str(data.get("time") or ""))
    planning_service.zone(data.get("timezone"))
    rule: dict[str, Any] = {
        "name": " ".join(str(data.get("name") or "").split())[:80],
        "action": action,
        "frequency": frequency,
        "weekday": int(data.get("weekday") or 0) % 7,
        "day": min(28, max(1, int(data.get("day") or 1))),
        "time": str(data["time"]).strip(),
        "timezone": str(data.get("timezone") or "UTC"),
    }
    if action in FIXED_ACTIONS:
        intent, command = FIXED_ACTIONS[action]
        rule.update(command=command, intent=intent, plan=None)
    elif action == "command":
        command = " ".join(str(data.get("command") or "").split())[:500]
        if len(command) < 3:
            raise ValueError("Write the command AMY should run, e.g. \"research retail AI trends\".")
        intent = _router.classify(command)
        if intent in BLOCKED_INTENTS:
            raise ValueError(
                "Recurring tasks cannot publish or schedule posts. Approve and schedule them yourself."
            )
        if intent == "GENERAL":
            raise ValueError(
                "AMY did not understand this command. Try research, competitors, keywords or a post."
            )
        rule.update(command=command, intent=intent, plan=None)
    else:
        plan = dict(data.get("plan") or {})
        weekdays = [int(d) for d in plan.get("weekdays") or [1, 3]][:7]
        planning_service.plan_slots(1, weekdays, str(plan.get("time") or "09:00"), rule["timezone"])
        rule.update(
            command="Plan next week's posts",
            intent="CONTENT_PLAN",
            plan={
                "weeks": 1,
                "weekdays": weekdays,
                "time": str(plan.get("time") or "09:00"),
                "with_posters": bool(plan.get("with_posters")),
                "background": "ai" if plan.get("background") == "ai" else "brand",
            },
        )
    rule["name"] = rule["name"] or rule["command"][:80]
    return rule


async def create(data: dict[str, Any], user_id: str | None) -> dict[str, Any]:
    store = get_store()
    if len(await store.list_recurring()) >= MAX_RULES:
        raise ValueError(f"A workspace can have up to {MAX_RULES} recurring tasks.")
    rule = validate(data)
    now = datetime.now(timezone.utc)
    return await store.add_recurring({
        **rule,
        "status": "ACTIVE",
        "next_run_at": planning_service.next_run(rule, now).isoformat(),
        "last_run_at": None,
        "last_task_id": None,
        "last_error": None,
        "created_by": user_id,
        "brand_id": current_brand_id(),
        "created_at": time.time(),
    })


async def update(rule_id: str, changes: dict[str, Any]) -> dict[str, Any] | None:
    store = get_store()
    current = await store.get_recurring(rule_id)
    if current is None:
        return None
    updates: dict[str, Any] = {}
    fields = ("name", "action", "command", "plan", "frequency", "weekday", "day", "time", "timezone")
    if any(k in changes for k in fields):
        rule = validate({**current, **{k: v for k, v in changes.items() if k in fields}})
        updates.update(rule)
    status = changes.get("status")
    if status in ("ACTIVE", "PAUSED"):
        updates["status"] = status
    if updates.get("status", current.get("status")) == "ACTIVE" and (
        "status" in updates or any(k in changes for k in fields)
    ):
        rule = {**current, **updates}
        updates["next_run_at"] = planning_service.next_run(rule, datetime.now(timezone.utc)).isoformat()
    if not updates:
        return current
    return await store.update_recurring(rule_id, **updates)


async def start_task(rule: dict[str, Any]) -> dict[str, Any]:
    """Start the rule's task now in the bound workspace (usage is charged like a command)."""

    intent = rule.get("intent") or _router.classify(str(rule.get("command") or ""))
    if intent in BLOCKED_INTENTS:
        raise ValueError("Recurring tasks cannot publish or schedule posts.")
    if intent_uses_ai(intent):
        await usage_service.consume(current_workspace_id(), usage_service.AI_RUNS)
    extra: dict[str, Any] = {}
    if intent == "CONTENT_PLAN":
        extra["input"] = {**(rule.get("plan") or {}), "timezone": rule.get("timezone"), "prepaid": 1}
    task = await _tasks.create_task(
        command=str(rule.get("command") or ""), task_type=intent, recurring_id=rule.get("id"), **extra
    )
    await _tasks.start(task)
    await get_store().update_recurring(
        rule["id"], last_task_id=task["id"], last_error=None,
        last_run_at=datetime.now(timezone.utc).isoformat(),
    )
    return task


async def run_due(now: datetime | None = None) -> int:
    claimed = await claim_due_recurring(now or datetime.now(timezone.utc), planning_service.next_run)
    for workspace_id, rule in claimed:
        with tenant(workspace_id, rule.get("created_by"), rule.get("brand_id")):
            try:
                await start_task(rule)
            except Exception as exc:
                message = getattr(exc, "message", None) or (
                    str(exc) if isinstance(exc, ValueError) else "The task could not start."
                )
                logger.warning("Recurring task %s did not start: %s", rule.get("id"), type(exc).__name__)
                await get_store().update_recurring(rule["id"], last_error=message[:300])
                await notification_service.notify(
                    "recurring.failed", f"Recurring task did not run: {rule.get('name') or 'task'}",
                    body=message[:300], link="/calendar",
                )
    return len(claimed)

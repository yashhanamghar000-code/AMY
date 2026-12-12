"""Recurring tasks (daily / weekly / monthly commands or content plans)."""

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.dependencies import WorkspaceContext, limit_commands, require
from app.core.exceptions import bad_request, not_found
from app.repositories import get_store
from app.services import audit_service, recurring_service

router = APIRouter(prefix="/recurring", tags=["Recurring tasks"])


class PlanSettings(BaseModel):
    weekdays: list[int] = Field(default_factory=lambda: [1, 3], max_length=7)
    time: str = Field("09:00", max_length=5)
    with_posters: bool = False
    background: Literal["brand", "ai"] = "brand"


class RecurringRequest(BaseModel):
    name: str = Field("", max_length=80)
    action: Literal["command", "content_plan", "trend_scan", "competitor_watch"] = "command"
    command: str = Field("", max_length=500)
    plan: PlanSettings | None = None
    frequency: Literal["daily", "weekly", "monthly"] = "weekly"
    weekday: int = Field(0, ge=0, le=6)
    day: int = Field(1, ge=1, le=28)
    time: str = Field("09:00", max_length=5)
    timezone: str = Field("UTC", max_length=64)


class RecurringUpdate(BaseModel):
    name: str | None = Field(None, max_length=80)
    command: str | None = Field(None, max_length=500)
    plan: PlanSettings | None = None
    frequency: Literal["daily", "weekly", "monthly"] | None = None
    weekday: int | None = Field(None, ge=0, le=6)
    day: int | None = Field(None, ge=1, le=28)
    time: str | None = Field(None, max_length=5)
    timezone: str | None = Field(None, max_length=64)
    status: Literal["ACTIVE", "PAUSED"] | None = None


def _public(rule: dict) -> dict:
    return {k: v for k, v in rule.items() if k not in ("created_by",)}


@router.get("")
async def list_rules(ctx: WorkspaceContext = Depends(require("read"))):
    return {"success": True, "data": [_public(r) for r in await get_store().list_recurring()]}


@router.post("")
async def create_rule(payload: RecurringRequest, ctx: WorkspaceContext = Depends(require("run_agents"))):
    try:
        rule = await recurring_service.create(payload.model_dump(), ctx.user.id)
    except ValueError as exc:
        raise bad_request(str(exc), "BAD_RECURRING") from exc
    await audit_service.record("recurring.created", target=rule["id"], details={"intent": rule["intent"]})
    return {"success": True, "data": _public(rule)}


@router.patch("/{rule_id}")
async def update_rule(
    rule_id: str, payload: RecurringUpdate, ctx: WorkspaceContext = Depends(require("run_agents"))
):
    try:
        rule = await recurring_service.update(rule_id, payload.model_dump(exclude_none=True))
    except ValueError as exc:
        raise bad_request(str(exc), "BAD_RECURRING") from exc
    if rule is None:
        raise not_found("Recurring task")
    await audit_service.record("recurring.updated", target=rule_id, details={"status": rule.get("status")})
    return {"success": True, "data": _public(rule)}


@router.delete("/{rule_id}")
async def delete_rule(rule_id: str, ctx: WorkspaceContext = Depends(require("run_agents"))):
    if not await get_store().delete_recurring(rule_id):
        raise not_found("Recurring task")
    await audit_service.record("recurring.deleted", target=rule_id)
    return {"success": True, "data": {"id": rule_id, "deleted": True}}


@router.post("/{rule_id}/run", dependencies=[Depends(limit_commands)])
async def run_rule(rule_id: str, ctx: WorkspaceContext = Depends(require("run_agents"))):
    rule = await get_store().get_recurring(rule_id)
    if rule is None:
        raise not_found("Recurring task")
    try:
        task = await recurring_service.start_task(rule)
    except ValueError as exc:
        raise bad_request(str(exc), "BAD_RECURRING") from exc
    return {"success": True, "data": {"task_id": task["id"], "status": "QUEUED"}}

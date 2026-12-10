"""Plans and Stripe subscription billing."""

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.api.dependencies import WorkspaceContext, require
from app.billing import stripe_billing
from app.billing.plans import PLANS
from app.core.config import get_settings
from app.core.exceptions import bad_request, forbidden
from app.services import audit_service

router = APIRouter(prefix="/billing", tags=["Billing"])


class PlanRequest(BaseModel):
    plan: str


@router.get("/plans")
async def plans():
    settings = get_settings()
    return {
        "success": True,
        "data": {
            "plans": [plan.as_dict() for plan in PLANS.values()],
            "billing_enabled": settings.billing_enabled,
            "dev_plan_switch": not settings.billing_enabled and settings.is_local_env,
        },
    }


@router.post("/checkout")
async def checkout(payload: PlanRequest, ctx: WorkspaceContext = Depends(require("manage_billing"))):
    url = await stripe_billing.create_checkout_session(ctx.workspace, ctx.user.email, payload.plan)
    return {"success": True, "data": {"url": url}}


@router.post("/portal")
async def portal(ctx: WorkspaceContext = Depends(require("manage_billing"))):
    url = await stripe_billing.create_portal_session(ctx.workspace)
    return {"success": True, "data": {"url": url}}


@router.post("/webhook")
async def webhook(request: Request):
    payload = await request.body()
    event = stripe_billing.verify_webhook(payload, request.headers.get("stripe-signature", ""))
    handled = await stripe_billing.handle_event(event)
    return {"success": True, "data": {"handled": handled}}


@router.post("/dev/set-plan")
async def dev_set_plan(payload: PlanRequest, ctx: WorkspaceContext = Depends(require("manage_billing"))):
    """Local development only: switch plan without payment."""

    settings = get_settings()
    if settings.billing_enabled or not settings.is_local_env:
        raise forbidden("Plan changes go through billing.")
    if payload.plan not in PLANS:
        raise bad_request("Unknown plan.", "INVALID_PLAN")
    await stripe_billing.set_workspace_plan(ctx.workspace_id, payload.plan, "active")
    await audit_service.record("billing.plan_changed", details={"plan": payload.plan, "dev": True})
    return {"success": True, "data": {"plan": payload.plan}}

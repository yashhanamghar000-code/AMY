"""
Stripe subscriptions through Stripe's REST API (no SDK).

Enabled only when STRIPE_SECRET_KEY is set and MOCK_MODE is false.
The webhook is the source of truth for a workspace's plan.
"""

import hashlib
import hmac
import json
import time
from typing import Any

import httpx

from app.billing.plans import PLANS
from app.core.config import get_settings
from app.core.exceptions import bad_request
from app.db.models import Workspace
from app.db.session import session_scope

API = "https://api.stripe.com/v1"
SIGNATURE_TOLERANCE_SECONDS = 300


def _require_enabled() -> None:
    if not get_settings().billing_enabled:
        raise bad_request("Billing is not enabled on this server.", "BILLING_DISABLED")


def _price_for(plan: str) -> str:
    settings = get_settings()
    price = {"pro": settings.stripe_price_pro, "agency": settings.stripe_price_agency}.get(plan)
    if not price:
        raise bad_request("This plan cannot be purchased.", "INVALID_PLAN")
    return price


def _plan_for_price(price_id: str | None) -> str | None:
    settings = get_settings()
    return {
        settings.stripe_price_pro: "pro",
        settings.stripe_price_agency: "agency",
    }.get(price_id or "")


async def _post(path: str, data: dict[str, Any]) -> dict[str, Any]:
    settings = get_settings()
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            f"{API}{path}", data=data, auth=(settings.stripe_secret_key or "", "")
        )
    if response.status_code >= 400:
        raise bad_request("The payment provider rejected the request.", "BILLING_ERROR")
    return response.json()


async def create_checkout_session(workspace: Workspace, email: str, plan: str) -> str:
    _require_enabled()
    app_url = get_settings().public_app_url.rstrip("/")
    data: dict[str, Any] = {
        "mode": "subscription",
        "line_items[0][price]": _price_for(plan),
        "line_items[0][quantity]": 1,
        "client_reference_id": workspace.id,
        "success_url": f"{app_url}/settings/billing?checkout=success",
        "cancel_url": f"{app_url}/settings/billing?checkout=cancelled",
        "metadata[workspace_id]": workspace.id,
        "metadata[plan]": plan,
        "subscription_data[metadata][workspace_id]": workspace.id,
        "subscription_data[metadata][plan]": plan,
    }
    if workspace.stripe_customer_id:
        data["customer"] = workspace.stripe_customer_id
    else:
        data["customer_email"] = email
    session = await _post("/checkout/sessions", data)
    return session["url"]


async def create_portal_session(workspace: Workspace) -> str:
    _require_enabled()
    if not workspace.stripe_customer_id:
        raise bad_request("This workspace has no subscription yet.", "NO_SUBSCRIPTION")
    session = await _post(
        "/billing_portal/sessions",
        {
            "customer": workspace.stripe_customer_id,
            "return_url": f"{get_settings().public_app_url.rstrip('/')}/settings/billing",
        },
    )
    return session["url"]


def verify_webhook(payload: bytes, signature_header: str, now: float | None = None) -> dict[str, Any]:
    """Check Stripe's ``Stripe-Signature`` header and return the event."""

    secret = get_settings().stripe_webhook_secret
    if not secret:
        raise bad_request("Webhook secret is not configured.", "BILLING_DISABLED")
    parts: dict[str, list[str]] = {}
    for item in signature_header.split(","):
        key, _, value = item.strip().partition("=")
        parts.setdefault(key, []).append(value)
    try:
        timestamp = int(parts["t"][0])
    except (KeyError, ValueError):
        raise bad_request("Invalid signature.", "BAD_SIGNATURE")
    if abs((now or time.time()) - timestamp) > SIGNATURE_TOLERANCE_SECONDS:
        raise bad_request("Signature expired.", "BAD_SIGNATURE")
    expected = hmac.new(
        secret.encode(), f"{timestamp}.".encode() + payload, hashlib.sha256
    ).hexdigest()
    if not any(hmac.compare_digest(expected, given) for given in parts.get("v1", [])):
        raise bad_request("Invalid signature.", "BAD_SIGNATURE")
    try:
        return json.loads(payload)
    except json.JSONDecodeError:
        raise bad_request("Invalid payload.", "BAD_PAYLOAD")


async def set_workspace_plan(
    workspace_id: str,
    plan: str,
    status: str,
    customer_id: str | None = None,
    subscription_id: str | None = None,
) -> bool:
    if plan not in PLANS:
        return False
    async with session_scope() as session:
        workspace = await session.get(Workspace, workspace_id)
        if workspace is None:
            return False
        workspace.plan = plan
        workspace.plan_status = status
        if customer_id:
            workspace.stripe_customer_id = customer_id
        if subscription_id:
            workspace.stripe_subscription_id = subscription_id
    return True


_ACTIVE = {"active", "trialing"}


async def handle_event(event: dict[str, Any]) -> bool:
    kind = event.get("type", "")
    obj = (event.get("data") or {}).get("object") or {}
    metadata = obj.get("metadata") or {}

    if kind == "checkout.session.completed":
        workspace_id = obj.get("client_reference_id") or metadata.get("workspace_id")
        plan = metadata.get("plan")
        if not workspace_id or not plan:
            return False
        return await set_workspace_plan(
            workspace_id, plan, "active", obj.get("customer"), obj.get("subscription")
        )

    if kind in {"customer.subscription.updated", "customer.subscription.deleted"}:
        workspace_id = metadata.get("workspace_id")
        if not workspace_id:
            return False
        items = ((obj.get("items") or {}).get("data")) or []
        price_id = ((items[0].get("price") or {}).get("id")) if items else None
        plan = metadata.get("plan") or _plan_for_price(price_id) or "free"
        status = obj.get("status", "canceled")
        if kind.endswith("deleted") or status in {"canceled", "unpaid", "incomplete_expired"}:
            return await set_workspace_plan(workspace_id, "free", "canceled")
        return await set_workspace_plan(
            workspace_id,
            plan,
            "active" if status in _ACTIVE else status,
            obj.get("customer"),
            obj.get("id"),
        )

    return False

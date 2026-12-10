"""Workspaces: isolation, roles, invitations, usage limits, billing, scheduler."""

import hashlib
import hmac
import json
import time
from datetime import datetime, timedelta, timezone

from tests.conftest import CLIENT_HEADER, onboard
from tests.helpers import run_command


def _post_id(account, topic="forecasting"):
    _, task = run_command(account, f"Write a LinkedIn post about {topic}")
    return task["result"]["agents"]["content"]["post_id"]


# ---------------------------------------------------------------- isolation


def test_workspaces_cannot_see_each_other(make_account):
    alice = make_account("alice@a.test", "Alpha Co")
    bob = make_account("bob@b.test", "Beta Co")
    onboard(alice, company_name="Alpha Co")
    post_id = _post_id(alice)

    assert bob.get("/api/v1/content").json()["data"] == []
    assert bob.get(f"/api/v1/content/{post_id}").status_code == 404
    assert bob.post(f"/api/v1/content/{post_id}/approve").status_code == 404
    assert bob.get("/api/v1/tasks").json()["data"] == []
    # Bob cannot select Alice's workspace with the header.
    response = bob.get("/api/v1/content", workspace_id=alice.workspace_id)
    assert response.status_code == 403
    assert (
        bob.get("/api/v1/workspaces/current/profile").json()["data"]["profile"]["company_name"] == "Beta Co"
    )


def test_user_can_own_several_workspaces_on_paid_plan(account):
    # free plan: 1 owned workspace
    assert account.post("/api/v1/workspaces", json={"name": "Second"}).status_code == 402
    account.post("/api/v1/billing/dev/set-plan", json={"plan": "pro"})
    created = account.post("/api/v1/workspaces", json={"name": "Second"}).json()["data"]
    assert account.get("/api/v1/content", workspace_id=created["id"]).json()["data"] == []
    assert len(account.get("/api/v1/workspaces").json()["data"]) == 2


# ---------------------------------------------------------------- onboarding


def test_onboarding_requires_core_fields(account):
    account.put("/api/v1/workspaces/current/profile", json={"company_name": "Acme"})
    response = account.post("/api/v1/workspaces/current/onboarding/complete")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "PROFILE_INCOMPLETE"
    onboard(account)
    assert account.get("/api/v1/workspaces/current").json()["data"]["onboarding_completed"] is True


# ---------------------------------------------------------------- invitations and roles


def _invite(owner, email, role):
    data = owner.post("/api/v1/workspaces/current/invitations", json={"email": email, "role": role}).json()[
        "data"
    ]
    return data["invite_link"].rsplit("/", 1)[1]


def _join(make_account, owner, email, role):
    member = make_account(email, None)
    token = _invite(owner, email, role)
    preview = member.client.get(f"/api/v1/invitations/{token}").json()["data"]
    assert preview["workspace_name"] == owner.workspaces[0]["name"]
    assert member.post(f"/api/v1/invitations/{token}/accept").status_code == 200
    member.workspace_id = owner.workspace_id
    return member


def test_invitation_flow_and_roles(account, make_account):
    onboard(account)
    account.post("/api/v1/billing/dev/set-plan", json={"plan": "pro"})  # free plan = 2 members
    post_id = _post_id(account)
    editor = _join(make_account, account, "ed@acme.test", "editor")
    viewer = _join(make_account, account, "vi@acme.test", "viewer")

    # viewer: read-only
    assert viewer.get(f"/api/v1/content/{post_id}").status_code == 200
    assert viewer.post("/api/v1/amy/command", json={"message": "research AI"}).status_code == 403
    assert viewer.patch(f"/api/v1/content/{post_id}", json={"hook": "x"}).status_code == 403

    # editor: can create and edit, not approve or manage
    assert editor.patch(f"/api/v1/content/{post_id}", json={"hook": "Editor hook"}).status_code == 200
    assert editor.post(f"/api/v1/content/{post_id}/approve").status_code == 403
    assert (
        editor.post("/api/v1/workspaces/current/invitations", json={"email": "x@y.test"}).status_code == 403
    )
    assert editor.get("/api/v1/workspaces/current/audit-log").status_code == 403

    members = account.get("/api/v1/workspaces/current/members").json()["data"]
    assert {m["role"] for m in members} == {"owner", "editor", "viewer"}

    # promote viewer -> admin, who can now approve
    account.patch(f"/api/v1/workspaces/current/members/{viewer.user['id']}", json={"role": "admin"})
    assert viewer.post(f"/api/v1/content/{post_id}/approve").status_code == 200

    actions = [e["action"] for e in account.get("/api/v1/workspaces/current/audit-log").json()["data"]]
    assert "member.invited" in actions and "post.approved" in actions


def test_invite_for_other_email_cannot_be_used(account, make_account):
    token = _invite(account, "right@acme.test", "editor")
    wrong = make_account("wrong@acme.test", None)
    assert wrong.post(f"/api/v1/invitations/{token}/accept").status_code == 403


def test_last_owner_cannot_leave(account):
    response = account.delete(f"/api/v1/workspaces/current/members/{account.user['id']}")
    assert response.status_code == 400


def test_member_limit_on_free_plan(account, make_account):
    _invite(account, "one@acme.test", "editor")  # owner + 1 pending = 2 = free limit
    response = account.post("/api/v1/workspaces/current/invitations", json={"email": "two@acme.test"})
    assert response.status_code == 402
    assert response.json()["error"]["code"] == "USAGE_LIMIT_REACHED"


# ---------------------------------------------------------------- usage limits


def test_ai_runs_are_metered(account, client):
    onboard(account)
    run_command(account, "Research AI agent trends")
    usage = account.get("/api/v1/workspaces/current/usage").json()["data"]
    assert usage["usage"]["ai_runs"]["used"] == 1
    assert usage["usage"]["ai_runs"]["limit"] == 30

    from app.services import usage_service

    client.portal.call(usage_service.consume, account.workspace_id, usage_service.AI_RUNS, 29)
    response = account.post("/api/v1/amy/command", json={"message": "Research more"})
    assert response.status_code == 402
    assert response.json()["error"]["code"] == "USAGE_LIMIT_REACHED"


# ---------------------------------------------------------------- linkedin


def test_linkedin_connect_in_mock_mode(account):
    assert account.get("/api/v1/linkedin/status").json()["data"]["connected"] is False
    data = account.post("/api/v1/linkedin/connect").json()["data"]
    assert data["connected"] is True
    status = account.get("/api/v1/linkedin/status").json()["data"]
    assert status["connected"] is True
    assert "access_token" not in json.dumps(status)
    assert account.delete("/api/v1/linkedin/connection").status_code == 200
    assert account.get("/api/v1/linkedin/status").json()["data"]["connected"] is False


# ---------------------------------------------------------------- scheduler


def test_due_scheduled_post_is_published_once(account, client):
    onboard(account)
    post_id = _post_id(account)
    account.post(f"/api/v1/content/{post_id}/approve")
    when = datetime.now(timezone.utc) + timedelta(minutes=5)
    account.post("/api/v1/calendar/schedule", json={"post_id": post_id, "scheduled_at": when.isoformat()})

    from app.scheduler.service import publish_due

    assert client.portal.call(publish_due, datetime.now(timezone.utc)) == 0
    later = when + timedelta(seconds=1)
    assert client.portal.call(publish_due, later) == 1
    assert client.portal.call(publish_due, later) == 0  # claimed only once

    assert account.get(f"/api/v1/content/{post_id}").json()["data"]["status"] == "PUBLISHED"
    assert account.get("/api/v1/calendar").json()["data"][0]["status"] == "PUBLISHED"


# ---------------------------------------------------------------- billing


def _signed(secret, payload, timestamp=None):
    timestamp = timestamp or int(time.time())
    signature = hmac.new(secret.encode(), f"{timestamp}.".encode() + payload, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={signature}"


def test_stripe_webhook_signature_and_plan_change(client, account, monkeypatch):
    from app.core.config import get_settings

    secret = "whsec_test_only"
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", secret)
    get_settings.cache_clear()
    event = {
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "client_reference_id": account.workspace_id,
                "metadata": {"plan": "pro"},
                "customer": "cus_1",
                "subscription": "sub_1",
            }
        },
    }
    payload = json.dumps(event).encode()

    bad = client.post(
        "/api/v1/billing/webhook",
        content=payload,
        headers={**CLIENT_HEADER, "stripe-signature": _signed("wrong", payload)},
    )
    assert bad.status_code == 400
    old = client.post(
        "/api/v1/billing/webhook",
        content=payload,
        headers={**CLIENT_HEADER, "stripe-signature": _signed(secret, payload, int(time.time()) - 3600)},
    )
    assert old.status_code == 400

    ok = client.post(
        "/api/v1/billing/webhook",
        content=payload,
        headers={**CLIENT_HEADER, "stripe-signature": _signed(secret, payload)},
    )
    assert ok.status_code == 200 and ok.json()["data"]["handled"] is True
    assert account.get("/api/v1/workspaces/current/usage").json()["data"]["plan"]["key"] == "pro"


def test_billing_plans_listed(client):
    plans = client.get("/api/v1/billing/plans").json()["data"]
    assert [p["key"] for p in plans["plans"]] == ["free", "pro", "agency"]


def test_asset_url_can_select_workspace_by_query(account, make_account):
    onboard(account)
    run_command(account, "Write a LinkedIn post about forecasting")
    _, task = run_command(account, "Create an image for the post")
    asset_id = task["result"]["agents"]["creative"]["result"]["asset_id"]
    url = f"/api/v1/assets/{asset_id}/file?workspace={account.workspace_id}"
    headers = {"Authorization": f"Bearer {account.token}"}
    assert account.client.get(url, headers=headers).status_code == 200

    stranger = make_account("img@other.test", "Other")
    response = stranger.client.get(url, headers={"Authorization": f"Bearer {stranger.token}"})
    assert response.status_code == 403

"""Group D planning: autopilot, pillar rotation, posting-time guidance, recurring tasks, notifications."""

from datetime import datetime, timedelta

from tests.conftest import onboard
from tests.helpers import run_command, wait_for_task
from tests.integration.test_multi_tenant import _join


def _pro(account):
    account.post("/api/v1/billing/dev/set-plan", json={"plan": "pro"})


def _autopilot(account, **body):
    response = account.post("/api/v1/calendar/autopilot", json={
        "weeks": 2, "weekdays": [1, 3], "time": "09:30", "timezone": "Europe/Berlin", **body,
    })
    assert response.status_code == 200, response.text
    task = wait_for_task(account, response.json()["data"]["task_id"], timeout=30)
    assert task["status"] == "COMPLETED", task
    return task


def test_autopilot_plans_posts_for_approval_and_never_schedules(account, make_account):
    onboard(account)
    _pro(account)
    editor = _join(make_account, account, "editor-plan@acme.test", "editor")
    task = _autopilot(account, with_posters=True, background="brand")
    plan = task["result"]["plan"]
    assert len(plan) == 4
    # Pillars rotate: Forecasting, Inventory, Forecasting, Inventory.
    assert [p["pillar"] for p in plan] == ["Forecasting", "Inventory", "Forecasting", "Inventory"]
    assert len({p["topic"] for p in plan}) == 4
    for entry in plan:
        when = datetime.fromisoformat(entry["planned_at"])
        local = when.astimezone(__import__("zoneinfo").ZoneInfo("Europe/Berlin"))
        assert local.weekday() in (1, 3) and (local.hour, local.minute) == (9, 30)
        assert entry["asset_id"]
        post = account.get(f"/api/v1/content/{entry['post_id']}").json()["data"]
        assert post["status"] == "REVIEW" and post["pillar"] == entry["pillar"]
        assert not post.get("scheduled_at") and not post.get("linkedin_post_id")
        assert post["image_asset_id"] == entry["asset_id"]
    assert account.get("/api/v1/calendar").json()["data"] == []  # nothing scheduled

    planned = account.get("/api/v1/calendar/planned").json()["data"]
    assert [p["id"] for p in planned] == [p["post_id"] for p in plan]

    # Approvers get one notification; the editor (cannot approve) does not see it.
    notes = account.get("/api/v1/notifications").json()["data"]
    assert notes["unread"] >= 1 and notes["items"][0]["type"] == "plan.ready"
    assert all(n["type"] != "plan.ready" for n in editor.get("/api/v1/notifications").json()["data"]["items"])

    pillars = account.get("/api/v1/calendar/pillars").json()["data"]
    assert {p["pillar"]: p["posts"] for p in pillars["pillars"]} == {"Forecasting": 2, "Inventory": 2}


def test_autopilot_needs_pillars_and_valid_settings(account):
    onboard(account, content_pillars=[])
    bad = account.post("/api/v1/calendar/autopilot", json={"weeks": 1})
    assert bad.status_code == 400 and "pillars" in bad.json()["error"]["message"]
    onboard(account)
    assert account.post("/api/v1/calendar/autopilot", json={"weeks": 9}).status_code == 422
    tz = account.post("/api/v1/calendar/autopilot", json={"weeks": 1, "timezone": "Mars/Base"})
    assert tz.status_code == 400
    time_bad = account.post("/api/v1/calendar/autopilot", json={"weeks": 1, "time": "25:00"})
    assert time_bad.status_code == 400


def test_plan_command_from_chat(account):
    onboard(account)
    _pro(account)
    body = {"message": "Plan 2 weeks of posts", "timezone": "UTC"}
    response = account.post("/api/v1/amy/command", json=body)
    data = response.json()["data"]
    assert data["intent"] == "CONTENT_PLAN"
    task = wait_for_task(account, data["task_id"], timeout=30)
    assert task["status"] == "COMPLETED", task
    assert len(task["result"]["plan"]) == 4  # Tue + Thu for two weeks
    assert all("asset_id" not in p for p in task["result"]["plan"])


def test_pillar_rotation_prefers_unused_pillars(account):
    onboard(account, content_pillars=["Forecasting", "Inventory", "Pricing"])
    _pro(account)
    run_command(account, "Write a LinkedIn post about forecasting")
    data = account.get("/api/v1/calendar/pillars").json()["data"]
    assert data["next"] == ["Forecasting", "Inventory", "Pricing"]  # nothing tagged yet
    _autopilot(account, weeks=1, weekdays=[0])
    data = account.get("/api/v1/calendar/pillars").json()["data"]
    assert data["next"][:2] == ["Inventory", "Pricing"]


def test_best_times_only_from_recorded_results(account, make_account):
    onboard(account)
    _pro(account)
    general = account.get("/api/v1/calendar/best-times?timezone=Europe/Berlin").json()["data"]
    assert general["basis"] == "general" and "not measured from your posts" in general["note"]
    assert general["weekdays"] == [] and general["times"] == []

    post_ids = []
    for i in range(5):
        _, task = run_command(account, f"Write a LinkedIn post about inventory tip {i}")
        post_id = task["result"]["agents"]["content"]["post_id"]
        draft = account.post(f"/api/v1/content/{post_id}/metrics", json={"reactions": 5})
        assert draft.status_code == 400  # not published yet
        account.post(f"/api/v1/content/{post_id}/approve")
        assert account.post(f"/api/v1/linkedin/publish/{post_id}").status_code == 200
        post_ids.append(post_id)

    for i, post_id in enumerate(post_ids[:4]):
        ok = account.post(f"/api/v1/content/{post_id}/metrics", json={"reactions": 10 + i, "comments": 2})
        assert ok.status_code == 200, ok.text
    still = account.get("/api/v1/calendar/best-times").json()["data"]
    assert still["basis"] == "general" and still["measured_posts"] == 4 and still["published_posts"] == 5

    account.post(f"/api/v1/content/{post_ids[4]}/metrics", json={"reactions": 3, "impressions": 900})
    data = account.get("/api/v1/calendar/best-times").json()["data"]
    assert data["basis"] == "your_data" and data["measured_posts"] == 5
    assert data["weekdays"][0]["posts"] == 5  # all published today
    assert "5 of your published posts" in data["note"]

    stranger = make_account("times-stranger@other.test", "Other Co")
    assert stranger.post(f"/api/v1/content/{post_ids[0]}/metrics", json={"reactions": 1}).status_code == 404


def test_recurring_tasks_validate_run_and_claim_once(account, make_account, client):
    onboard(account)
    _pro(account)
    blocked = account.post("/api/v1/recurring", json={"command": "publish the latest post", "time": "08:00"})
    assert blocked.status_code == 400 and "cannot publish" in blocked.json()["error"]["message"]
    vague = account.post("/api/v1/recurring", json={"command": "hello there", "time": "08:00"})
    assert vague.status_code == 400

    rule = account.post("/api/v1/recurring", json={
        "name": "Monday research", "command": "research retail AI trends", "frequency": "weekly",
        "weekday": 0, "time": "08:00", "timezone": "Europe/Berlin",
    }).json()["data"]
    assert rule["intent"] == "RESEARCH" and rule["status"] == "ACTIVE" and "created_by" not in rule
    first = datetime.fromisoformat(rule["next_run_at"])
    assert first.astimezone(__import__("zoneinfo").ZoneInfo("Europe/Berlin")).weekday() == 0

    from app.services.recurring_service import run_due

    later = first + timedelta(minutes=1)
    assert client.portal.call(run_due, later) == 1
    assert client.portal.call(run_due, later) == 0  # claimed only once
    rule = account.get("/api/v1/recurring").json()["data"][0]
    assert datetime.fromisoformat(rule["next_run_at"]) == first + timedelta(days=7)
    task = wait_for_task(account, rule["last_task_id"])
    assert task["status"] == "COMPLETED" and task["task_type"] == "RESEARCH"

    paused = account.patch(f"/api/v1/recurring/{rule['id']}", json={"status": "PAUSED"}).json()["data"]
    assert paused["status"] == "PAUSED"
    assert client.portal.call(run_due, later + timedelta(days=30)) == 0

    run_now = account.post(f"/api/v1/recurring/{rule['id']}/run")
    assert run_now.status_code == 200
    assert wait_for_task(account, run_now.json()["data"]["task_id"])["status"] == "COMPLETED"

    stranger = make_account("recurring-stranger@other.test", "Other Co")
    assert stranger.get("/api/v1/recurring").json()["data"] == []
    assert stranger.patch(f"/api/v1/recurring/{rule['id']}", json={"status": "ACTIVE"}).status_code == 404
    assert stranger.delete(f"/api/v1/recurring/{rule['id']}").status_code == 404
    assert account.delete(f"/api/v1/recurring/{rule['id']}").status_code == 200


def test_recurring_content_plan(account, client):
    onboard(account)
    _pro(account)
    rule = account.post("/api/v1/recurring", json={
        "action": "content_plan", "frequency": "weekly", "weekday": 4, "time": "16:00",
        "plan": {"weekdays": [2], "time": "10:00"},
    }).json()["data"]
    assert rule["intent"] == "CONTENT_PLAN"
    from app.services.recurring_service import run_due

    due = datetime.fromisoformat(rule["next_run_at"]) + timedelta(seconds=5)
    assert client.portal.call(run_due, due) == 1
    rule = account.get("/api/v1/recurring").json()["data"][0]
    task = wait_for_task(account, rule["last_task_id"], timeout=30)
    assert task["status"] == "COMPLETED" and len(task["result"]["plan"]) == 1


def test_review_notifications_and_read_state(account, make_account):
    onboard(account)
    _pro(account)
    editor = _join(make_account, account, "editor-notes@acme.test", "editor")
    _, task = run_command(editor, "Write a LinkedIn post about inventory planning")
    post_id = task["result"]["agents"]["content"]["post_id"]
    assert editor.post(f"/api/v1/content/{post_id}/review").status_code == 200

    owner_notes = account.get("/api/v1/notifications").json()["data"]
    review = next(n for n in owner_notes["items"] if n["type"] == "post.review")
    assert review["post_id"] == post_id and not review["read"] and review["link"].startswith("/posts")
    editor_items = editor.get("/api/v1/notifications").json()["data"]["items"]
    assert all(n["type"] != "post.review" for n in editor_items)
    # The editor cannot mark an approvers-only notification.
    assert editor.post(f"/api/v1/notifications/{review['id']}/read").status_code == 404

    account.post(f"/api/v1/content/{post_id}/reject", json={"reason": "Add a customer example"})
    editor_notes = editor.get("/api/v1/notifications").json()["data"]
    change = next(n for n in editor_notes["items"] if n["type"] == "post.changes_requested")
    assert "customer example" in change["body"]

    assert account.post(f"/api/v1/notifications/{review['id']}/read").status_code == 200
    after = account.get("/api/v1/notifications").json()["data"]
    assert next(n for n in after["items"] if n["id"] == review["id"])["read"]
    assert account.post("/api/v1/notifications/read-all").status_code == 200
    assert account.get("/api/v1/notifications").json()["data"]["unread"] == 0
    assert editor.get("/api/v1/notifications").json()["data"]["unread"] >= 1  # per-user read state

    stranger = make_account("notes-stranger@other.test", "Other Co")
    assert stranger.get("/api/v1/notifications").json()["data"]["items"] == []
    assert stranger.post(f"/api/v1/notifications/{review['id']}/read").status_code == 404


def test_review_email_goes_to_approvers_only(account, make_account, monkeypatch):
    from app.core.config import get_settings
    from app.services import email_service

    onboard(account)
    _pro(account)
    editor = _join(make_account, account, "editor-mail@acme.test", "editor")
    settings = get_settings()
    monkeypatch.setattr(settings, "smtp_host", "smtp.invalid")
    monkeypatch.setattr(settings, "smtp_from", "amy@acme.test")
    sent = []

    async def fake_send(**kwargs):
        sent.append(kwargs)
        return True

    monkeypatch.setattr(email_service, "send_notification", fake_send)
    _, task = run_command(editor, "Write a LinkedIn post about pricing")
    post_id = task["result"]["agents"]["content"]["post_id"]
    editor.post(f"/api/v1/content/{post_id}/review")
    assert [m["to"] for m in sent] == ["owner@acme.test"]
    assert "Waiting for approval" in sent[0]["subject"] and "/posts?post=" in sent[0]["link"]
    assert "body" in sent[0] and len(sent[0]["body"]) < 200  # no post text in e-mails

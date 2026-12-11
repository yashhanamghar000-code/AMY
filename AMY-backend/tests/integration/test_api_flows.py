"""
End-to-end API flows in mock mode (no network, no keys).

command -> agent -> stored post -> edit -> approve -> schedule / publish,
plus the security guards and the legacy /api alias.
"""

from datetime import datetime, timedelta, timezone

import pytest
from starlette.websockets import WebSocketDisconnect

from tests.conftest import onboard
from tests.helpers import run_command, wait_for_task


def test_write_without_client_header_is_rejected(client, account):
    response = client.post(
        "/api/v1/amy/command",
        json={"message": "research AI"},
        headers={"Authorization": f"Bearer {account.token}"},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "CLIENT_HEADER_REQUIRED"


def test_api_requires_sign_in(client):
    response = client.get("/api/v1/tasks")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_websocket_rejects_foreign_origin(client, account):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(
            f"/ws?workspace={account.workspace_id}&token={account.token}",
            headers={"origin": "https://evil.example"},
        ) as ws:
            ws.receive_json()


def test_websocket_rejects_anonymous(client, account):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(f"/ws?workspace={account.workspace_id}") as ws:
            ws.receive_json()


def test_websocket_accepts_member_and_streams_events(client, account):
    onboard(account)
    with client.websocket_connect(
        f"/ws?workspace={account.workspace_id}&token={account.token}",
        headers={"origin": "http://localhost:5173"},
    ) as ws:
        assert ws.receive_json()["type"] == "connection.ready"
        run_command(account, "Research AI agent trends")
        types = {ws.receive_json()["type"] for _ in range(4)}
        assert "task.created" in types


def test_legacy_alias_still_served(client):
    assert client.get("/api/health").status_code == 200
    assert "/api/health" not in client.get("/openapi.json").json()["paths"]


def test_every_agent_runs(account):
    onboard(account)
    for message in (
        "Research AI agent trends",
        "Analyze our competitors",
        "Suggest keywords and hashtags for demand forecasting",
        "Write a LinkedIn post about demand forecasting",
        "Create an image for the post",
    ):
        _, task = run_command(account, message)
        assert task["status"] == "COMPLETED", (message, task)

    assert len(account.get("/api/v1/research").json()["data"]) == 1
    assert len(account.get("/api/v1/competitors").json()["data"]) == 1
    assert len(account.get("/api/v1/keywords").json()["data"]) == 1


def test_post_uses_the_workspace_company(account):
    onboard(account, company_name="Northwind Bakery", preferred_hashtags=["#Bread"])
    run_command(account, "Write a LinkedIn post about sourdough")
    post = account.get("/api/v1/content").json()["data"][-1]

    assert "Northwind Bakery" in post["title"] + post["body"]
    assert post["hashtags"] == ["#Bread"]
    text = str(post).lower()
    assert "ctons" not in text


def test_command_to_published_post_flow(account):
    onboard(account)
    _, task = run_command(account, "Write a LinkedIn post about inventory planning")
    post_id = task["result"]["agents"]["content"]["post_id"]

    post = account.get(f"/api/v1/content/{post_id}").json()["data"]
    assert post["status"] == "DRAFT"

    edited = account.patch(f"/api/v1/content/{post_id}", json={"hook": "A better hook."}).json()["data"]
    assert edited["hook"] == "A better hook."

    # publishing needs approval first
    response = account.post(f"/api/v1/linkedin/publish/{post_id}")
    assert response.status_code == 400

    assert account.post(f"/api/v1/content/{post_id}/approve").json()["data"]["status"] == "APPROVED"

    published = account.post(f"/api/v1/linkedin/publish/{post_id}").json()["data"]
    assert published["status"] == "PUBLISHED"
    assert published["linkedin_post_id"].startswith("MOCK_POST_")

    again = account.post(f"/api/v1/linkedin/publish/{post_id}").json()["data"]
    assert again["status"] == "ALREADY_PUBLISHED"

    final = account.get(f"/api/v1/content/{post_id}").json()["data"]
    assert final["status"] == "PUBLISHED"
    # editing a published post is refused
    assert account.patch(f"/api/v1/content/{post_id}", json={"hook": "x"}).status_code == 400


def test_schedule_and_cancel(account):
    onboard(account)
    _, task = run_command(account, "Write a LinkedIn post about retail")
    post_id = task["result"]["agents"]["content"]["post_id"]
    account.post(f"/api/v1/content/{post_id}/approve")

    when = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    scheduled = account.post(
        "/api/v1/calendar/schedule", json={"post_id": post_id, "scheduled_at": when}
    ).json()["data"]
    assert scheduled["status"] == "SCHEDULED"
    assert account.get(f"/api/v1/content/{post_id}").json()["data"]["status"] == "SCHEDULED"
    assert len(account.get("/api/v1/calendar").json()["data"]) == 1

    assert account.post(f"/api/v1/calendar/{scheduled['id']}/cancel").status_code == 200
    assert account.get(f"/api/v1/content/{post_id}").json()["data"]["status"] == "APPROVED"
    assert account.post(f"/api/v1/calendar/{scheduled['id']}/cancel").status_code == 404


def test_schedule_in_the_past_is_rejected(account):
    onboard(account)
    _, task = run_command(account, "Write a LinkedIn post about retail")
    post_id = task["result"]["agents"]["content"]["post_id"]
    account.post(f"/api/v1/content/{post_id}/approve")
    response = account.post(
        "/api/v1/calendar/schedule",
        json={"post_id": post_id, "scheduled_at": "2020-01-01T10:00:00+00:00"},
    )
    assert response.status_code == 400


def test_natural_language_schedule_fails_with_hint(account):
    data, task = run_command(account, "schedule this post for Monday 9am")
    assert data["intent"] == "LINKEDIN_SCHEDULE"
    assert task["status"] == "FAILED"
    assert "Schedule" in task["error"]


def test_cancel_finished_task_keeps_result(account):
    _, task = run_command(account, "Research AI agent trends")
    cancelled = account.post(f"/api/v1/tasks/{task['id']}/cancel").json()["data"]
    assert cancelled["status"] == "COMPLETED"


def test_empty_command_rejected(account):
    response = account.post("/api/v1/amy/command", json={"message": "   "})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "EMPTY_COMMAND"


def test_creative_image_is_served_only_to_members(account, make_account):
    onboard(account)
    run_command(account, "Write a LinkedIn post about forecasting")
    _, task = run_command(account, "Create an image for the post")
    asset_id = task["result"]["agents"]["creative"]["result"]["asset_id"]

    response = account.get(f"/api/v1/assets/{asset_id}/file")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/png")
    assert response.content.startswith(b"\x89PNG")
    assert "sandbox" in response.headers["content-security-policy"]

    # The poster text is real text in the SVG export (not painted by a model).
    svg = account.get(f"/api/v1/assets/{asset_id}/file?format=svg")
    assert svg.headers["content-type"].startswith("image/svg+xml")
    assert b"ACME ANALYTICS" in svg.content

    jpg = account.get(f"/api/v1/assets/{asset_id}/file?format=jpg&download=true")
    assert jpg.content.startswith(b"\xff\xd8")
    assert "attachment" in jpg.headers["content-disposition"]

    stranger = make_account("stranger@other.test", "Other Co")
    assert stranger.get(f"/api/v1/assets/{asset_id}/file").status_code == 404


def test_content_generate_endpoint(account):
    onboard(account)
    response = account.post("/api/v1/content/generate", json={"topic": "warehouse robots"})
    task = wait_for_task(account, response.json()["data"]["task_id"])
    assert task["status"] == "COMPLETED"
    assert account.get("/api/v1/content").json()["data"][-1]["topic"] == "warehouse robots"

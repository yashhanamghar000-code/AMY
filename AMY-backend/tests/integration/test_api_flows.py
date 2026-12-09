"""
End-to-end API flows in mock mode (no network, no keys).

Covers: command -> agent -> stored post -> review -> approve -> schedule
-> publish, plus the security guards and the legacy /api alias.
"""

import time
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.main import app

HEADERS = {"X-AMY-Client": "tests"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def wait_for_task(client, task_id, timeout=10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        task = client.get(f"/api/v1/tasks/{task_id}").json()["data"]
        if task["status"] in {"COMPLETED", "FAILED", "CANCELLED"}:
            return task
        time.sleep(0.05)
    raise AssertionError(f"task {task_id} did not finish: {task}")


def test_health_hides_ai_vendor(client):
    data = client.get("/api/v1/health").json()["data"]

    assert data["services"]["ai"] == "mock"
    body = str(data).lower()
    for vendor in ("openai", "claude", "anthropic", "gemini"):
        assert vendor not in body


def test_post_without_client_header_is_rejected(client):
    response = client.post("/api/v1/amy/command", json={"message": "research AI"})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "CLIENT_HEADER_REQUIRED"


def test_websocket_rejects_foreign_origin(client):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(
            "/ws", headers={"origin": "https://evil.example"}
        ) as ws:
            ws.receive_json()


def test_websocket_accepts_allowed_origin(client):
    with client.websocket_connect(
        "/ws", headers={"origin": "http://localhost:5173"}
    ) as ws:
        assert ws.receive_json()["type"] == "connection.ready"


def test_legacy_alias_still_served(client):
    assert client.get("/api/health").status_code == 200
    assert "/api/health" not in client.get("/openapi.json").json()["paths"]


def test_command_to_published_post_flow(client):
    # 1. natural-language command creates a post through the content agent
    response = client.post(
        "/api/v1/amy/command",
        json={"message": "Write a LinkedIn post about AI agents"},
        headers=HEADERS,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["intent"] == "CONTENT_GENERATION"

    task = wait_for_task(client, data["task_id"])
    assert task["status"] == "COMPLETED", task

    posts = client.get("/api/v1/content").json()["data"]
    post_id = posts[-1]["id"]

    # 2. review + approve
    reviewed = client.post(f"/api/v1/content/{post_id}/review", headers=HEADERS)
    assert reviewed.status_code == 200
    approved = client.post(f"/api/v1/content/{post_id}/approve", headers=HEADERS)
    assert approved.json()["data"]["status"] == "APPROVED"

    # 3. schedule for "now" -> the scheduler must publish it (was always FAILED)
    scheduled = client.post(
        "/api/v1/calendar/schedule",
        json={
            "post_id": post_id,
            "scheduled_at": datetime.now(timezone.utc).isoformat(),
        },
        headers=HEADERS,
    ).json()["data"]

    deadline = time.time() + 5
    entry = None
    while time.time() < deadline:
        entries = client.get("/api/v1/calendar").json()["data"]
        entry = next(e for e in entries if e["id"] == scheduled["id"])
        if entry["status"] != "SCHEDULED":
            break
        time.sleep(0.05)

    assert entry["status"] == "PUBLISHED", entry
    post = client.get(f"/api/v1/content/{post_id}").json()["data"]
    assert post["status"] == "PUBLISHED"


def test_nl_schedule_command_fails_cleanly(client):
    data = client.post(
        "/api/v1/amy/command",
        json={"message": "schedule the latest post"},
        headers=HEADERS,
    ).json()["data"]

    task = wait_for_task(client, data["task_id"])
    assert task["status"] == "FAILED"
    assert "calendar" in task["error"]


def test_cancel_does_not_overwrite_finished_task(client):
    data = client.post(
        "/api/v1/amy/command",
        json={"message": "research AI trends"},
        headers=HEADERS,
    ).json()["data"]
    finished = wait_for_task(client, data["task_id"])

    cancelled = client.post(
        f"/api/v1/tasks/{data['task_id']}/cancel", headers=HEADERS
    ).json()["data"]

    assert cancelled["status"] == finished["status"]


def test_company_profile_loaded_from_config(client):
    profile = client.get("/api/v1/memory/company").json()["data"]
    assert profile["company_name"]

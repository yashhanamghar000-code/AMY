"""Group H: daily standup endpoint and voice transcription (fake speech model)."""

from app.integrations.voice import stt
from tests.conftest import onboard
from tests.helpers import run_command


def test_standup_from_real_records(account, make_account):
    onboard(account)
    account.post("/api/v1/billing/dev/set-plan", json={"plan": "pro"})
    _, task = run_command(account, "Write a LinkedIn post about inventory")
    post_id = task["result"]["agents"]["content"]["post_id"]
    account.post(f"/api/v1/content/{post_id}/review")
    data = account.get("/api/v1/standup?timezone=Europe/Berlin").json()["data"]
    assert data["timezone"] == "Europe/Berlin"
    assert data["summary"].startswith("Since yesterday: 1 post draft finished.")
    assert data["waiting"]["review"] == 1
    assert {"review", "plan", "trends"} <= {s["id"] for s in data["suggestions"]}

    stranger = make_account("standup-stranger@other.test", "Other Co")
    assert stranger.get("/api/v1/standup").json()["data"]["waiting"]["review"] == 0


def test_voice_falls_back_to_browser_without_a_model(account, monkeypatch):
    onboard(account)
    monkeypatch.setattr(stt, "installed", lambda: False)
    assert account.get("/api/v1/voice/status").json()["data"]["method"] == "browser"
    blocked = account.client.post(
        "/api/v1/voice/transcribe",
        headers=account.headers(),
        files={"file": ("a.webm", b"abc", "audio/webm")},
    )
    assert blocked.json()["error"]["code"] == "VOICE_UNAVAILABLE"


def test_voice_transcribes_with_local_model(account, make_account, monkeypatch):
    onboard(account)
    monkeypatch.setattr(stt, "installed", lambda: True)
    seen = {}

    def fake_run(path):
        with open(path, "rb") as fh:
            seen["bytes"] = fh.read()
        return "research retail trends"

    monkeypatch.setattr(stt, "_run", fake_run)
    assert account.get("/api/v1/voice/status").json()["data"] == {
        "enabled": True,
        "method": "server",
        "max_seconds": 30,
    }
    ok = account.client.post(
        "/api/v1/voice/transcribe",
        headers=account.headers(),
        files={"file": ("a.webm", b"fake-audio", "audio/webm;codecs=opus")},
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["data"]["text"] == "research retail trends" and seen["bytes"] == b"fake-audio"
    bad = account.client.post(
        "/api/v1/voice/transcribe", headers=account.headers(), files={"file": ("a.txt", b"x", "text/plain")}
    )
    assert bad.json()["error"]["code"] == "BAD_AUDIO"
    viewer_like = make_account("voice-stranger@other.test", None)
    assert viewer_like.client.post(
        "/api/v1/voice/transcribe",
        headers=viewer_like.headers(),
        files={"file": ("a.webm", b"x", "audio/webm")},
    ).status_code in (400, 403)

"""Campaign, poster editing, model status and brand assets (mock mode, offline)."""

import io

from PIL import Image

from tests.conftest import onboard
from tests.helpers import wait_for_task
from tests.integration.test_multi_tenant import _join

PNG_MAGIC = b"\x89PNG"


def _png(size=(64, 32), fmt="PNG") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, (20, 90, 200)).save(out, fmt)
    return out.getvalue()


def _campaign(account, **fields):
    body = {"topic": "Demand forecasting for retail", "layout": "left_panel", "aspect_ratio": "4:5", **fields}
    response = account.post("/api/v1/creative/campaigns", json=body)
    assert response.status_code == 200, response.text
    task = wait_for_task(account, response.json()["data"]["task_id"])
    assert task["status"] == "COMPLETED", task
    return task


def test_campaign_runs_research_content_and_poster(account):
    onboard(account, brand_colors=["#112233", "not-a-colour", "#ABC"])
    task = _campaign(account, headline="Forecast smarter")
    agents = task["result"]["agents"]
    assert list(agents) == ["research", "content", "creative"]

    creative = agents["creative"]["result"]
    post_id = agents["content"]["post_id"]
    assert creative["post_id"] == post_id
    assert creative["layout"] == "left_panel"
    assert creative["headline"] == "Forecast smarter"
    assert set(creative["formats"]) == {"png", "jpg", "svg"}

    post = account.get(f"/api/v1/content/{post_id}").json()["data"]
    assert post["image_asset_id"] == creative["asset_id"]

    png = account.get(f"/api/v1/assets/{creative['asset_id']}/file")
    assert png.content.startswith(PNG_MAGIC)
    with Image.open(io.BytesIO(png.content)) as image:
        assert image.size == (1080, 1350)

    profile = account.get("/api/v1/workspaces/current/profile").json()["data"]["profile"]
    assert profile["brand_colors"] == ["#112233", "#aabbcc"]


def test_campaign_validates_topic(account):
    onboard(account)
    assert account.post("/api/v1/creative/campaigns", json={"topic": "x"}).status_code == 422


def test_poster_rerender_keeps_background(account):
    onboard(account)
    creative = _campaign(account)["result"]["agents"]["creative"]["result"]
    response = account.post(
        f"/api/v1/creative/posters/{creative['asset_id']}/render",
        json={"headline": "New headline", "ratio": "16:9", "layout": "centered"},
    )
    assert response.status_code == 200, response.text
    poster = response.json()["data"]
    assert poster["id"] != creative["asset_id"]
    assert poster["poster"]["headline"] == "New headline"
    assert (poster["width"], poster["height"]) == (1920, 1080)
    assert poster["background_asset_id"]
    svg = account.get(f"/api/v1/assets/{poster['id']}/file?format=svg")
    assert b"New headline" in svg.content


def test_rerender_unknown_poster_is_404(account):
    onboard(account)
    response = account.post("/api/v1/creative/posters/nope/render", json={"headline": "x"})
    assert response.status_code == 404


def test_poster_is_isolated_between_workspaces(account, make_account):
    onboard(account)
    creative = _campaign(account)["result"]["agents"]["creative"]["result"]
    stranger = make_account("stranger@other.test", "Other Co")
    onboard(stranger, company_name="Other Co")
    response = stranger.post(
        f"/api/v1/creative/posters/{creative['asset_id']}/render", json={"headline": "x"}
    )
    assert response.status_code == 404


def test_creative_options(account):
    data = account.get("/api/v1/creative/options").json()["data"]
    assert {r["id"] for r in data["ratios"]} >= {"1:1", "4:5", "1.91:1"}
    assert "bottom_band" in {item["id"] for item in data["layouts"]}
    assert "corporate" in {item["id"] for item in data["styles"]}


def test_model_status_detail_only_for_admins(account, make_account):
    owner_view = account.get("/api/v1/models/status").json()["data"]
    assert owner_view["content_model"]["state"] == "mock"
    assert owner_view["content_model"]["available"] is True
    assert "model" in owner_view["content_model"]
    assert "gpu" in owner_view

    viewer = _join(make_account, account, "viewer@acme.test", "viewer")
    viewer_view = viewer.get("/api/v1/models/status").json()["data"]
    assert "model" not in viewer_view["content_model"]
    assert "gpu" not in viewer_view
    text = str(viewer_view).lower() + str(owner_view).lower()
    for leaked in ("http://", "127.0.0.1", "11434", "8188", "ollama", "comfy"):
        assert leaked not in text, leaked

    assert viewer.post("/api/v1/models/release").status_code == 403
    assert account.post("/api/v1/models/release").status_code == 200


def _upload(account, data, name="logo.png", mime="image/png"):
    headers = account.headers()
    return account.client.post(
        "/api/v1/workspaces/current/profile/logo", files={"file": (name, data, mime)}, headers=headers
    )


def test_logo_upload_and_use_on_poster(account):
    onboard(account)
    response = _upload(account, _png(fmt="JPEG"), "logo.jpg", "image/jpeg")
    assert response.status_code == 200, response.text
    logo_id = response.json()["data"]["profile"]["logo_asset_id"]
    assert logo_id
    logo = account.get(f"/api/v1/assets/{logo_id}/file")
    assert logo.content.startswith(PNG_MAGIC)  # re-encoded

    creative = _campaign(account)["result"]["agents"]["creative"]["result"]
    assert account.get(f"/api/v1/assets/{creative['asset_id']}/file").status_code == 200

    removed = account.delete("/api/v1/workspaces/current/profile/logo")
    assert removed.json()["data"]["profile"]["logo_asset_id"] in ("", None)


def test_logo_upload_rejects_bad_files(account):
    onboard(account)
    bad = _upload(account, b"<svg onload=alert(1)>", "x.svg", "image/svg+xml")
    assert bad.status_code == 400
    assert bad.json()["error"]["code"] == "LOGO_INVALID"
    big = _upload(account, b"0" * (2 * 1024 * 1024 + 10))
    assert big.json()["error"]["code"] == "LOGO_TOO_LARGE"


def test_asset_details_for_the_editor(account, make_account):
    onboard(account)
    task = _campaign(account, headline="Forecast smarter")
    asset_id = task["result"]["agents"]["creative"]["result"]["asset_id"]
    data = account.get(f"/api/v1/assets/{asset_id}").json()["data"]
    assert data["asset_type"] == "poster"
    assert data["poster"]["headline"] == "Forecast smarter"
    assert data["formats"] == ["jpg", "png", "svg"]
    assert "storage_key" not in data and "image_prompt" not in data

    other = make_account("viewer2@other.test", "Other Co")
    onboard(other, company_name="Other Co")
    assert other.get(f"/api/v1/assets/{asset_id}").status_code == 404


def test_campaign_reports_image_steps(account):
    onboard(account)
    events = []
    from app import events as event_bus

    original = event_bus.publish

    async def spy(event, workspace_id=None):
        events.append(event)
        return await original(event, workspace_id)

    event_bus.publish = spy
    try:
        _campaign(account)
    finally:
        event_bus.publish = original
    messages = [e.get("message", "") for e in events if e.get("type") == "agent.progress"]
    assert "Painting the background image (step 4 of 4)" in messages


def _capture_briefs(monkeypatch):
    from app.services import image_service

    briefs: list[str] = []
    real = image_service.build_image_prompt

    def spy(brief, *args, **kwargs):
        briefs.append(brief)
        return real(brief, *args, **kwargs)

    monkeypatch.setattr(image_service, "build_image_prompt", spy)
    return briefs


def test_campaign_picture_follows_the_topic(account, monkeypatch):
    onboard(account)
    briefs = _capture_briefs(monkeypatch)
    _campaign(account, topic="Carbon CO2 coming soon")
    assert briefs and "carbon" in briefs[-1] and "smokestacks" in briefs[-1]


def test_campaign_passes_the_users_picture_description(account, monkeypatch):
    onboard(account)
    briefs = _capture_briefs(monkeypatch)
    _campaign(account, topic="Carbon CO2 coming soon", image_brief="factory chimneys beside a green forest")
    assert briefs[-1] == "factory chimneys beside a green forest"
    assert account.post(
        "/api/v1/creative/campaigns", json={"topic": "Carbon CO2", "image_brief": "x" * 601}
    ).status_code == 422

"""Group C visuals: templates, research figures, photo backgrounds, instant posters, picture edits (mock)."""

import io

from PIL import Image

from tests.conftest import onboard
from tests.helpers import wait_for_task

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def _campaign(account, **fields):
    body = {"topic": "Demand forecasting for retail", "aspect_ratio": "1:1", **fields}
    response = account.post("/api/v1/creative/campaigns", json=body)
    assert response.status_code == 200, response.text
    task = wait_for_task(account, response.json()["data"]["task_id"])
    assert task["status"] == "COMPLETED", task
    return task["result"]["agents"]


def _post_id(account):
    response = account.post("/api/v1/content/generate", json={"topic": "Demand forecasting"})
    task = wait_for_task(account, response.json()["data"]["task_id"])
    return task["result"]["agents"]["content"]["post_id"]


def _photo_bytes(size=(800, 600), fmt="JPEG"):
    out = io.BytesIO()
    Image.new("RGB", size, (40, 120, 200)).save(out, fmt)
    return out.getvalue()


def _upload(account, data, name="photo.jpg", mime="image/jpeg"):
    return account.post("/api/v1/creative/photos", files={"file": (name, data, mime)})


def test_options_list_templates_backgrounds_and_qualities(account):
    onboard(account)
    data = account.get("/api/v1/creative/options").json()["data"]
    ids = [t["id"] for t in data["templates"]]
    assert {"quote", "stat", "chart", "event", "hiring", "launch"} <= set(ids)
    assert [b["id"] for b in data["backgrounds"]] == ["ai", "brand", "photo"]
    assert [q["id"] for q in data["qualities"]] == ["fast", "high"]
    assert "checkpoint" not in str(data).lower() and "safetensors" not in str(data)


def test_template_preview_png(account):
    onboard(account)
    response = account.get("/api/v1/creative/templates/stat/preview")
    assert response.status_code == 200
    assert response.content.startswith(PNG_MAGIC)
    with Image.open(io.BytesIO(response.content)) as image:
        assert image.size == (360, 360)
    assert account.get("/api/v1/creative/templates/nope/preview").status_code == 404


def test_figures_come_from_research_text(account):
    onboard(account)
    empty = account.get("/api/v1/creative/figures").json()["data"]
    assert empty["figures"] == [] and "No research" in empty["note"]

    agents = _campaign(account)
    post_id = agents["content"]["post_id"]
    data = account.get(f"/api/v1/creative/figures?post_id={post_id}").json()["data"]
    values = [f["value"] for f in data["figures"]]
    assert "62%" in values
    for figure in data["figures"]:
        assert figure["value"].replace("x", "") in figure["sentence"].replace("x", "")
        assert figure["url"]
    assert account.get("/api/v1/creative/figures?post_id=missing").status_code == 404


def test_photo_upload_validation_and_isolation(account, make_account):
    onboard(account)
    ok = _upload(account, _photo_bytes())
    assert ok.status_code == 200, ok.text
    photo = ok.json()["data"]
    assert photo["asset_type"] == "photo" and "storage_key" not in photo

    assert _upload(account, b"not an image", "x.jpg").json()["error"]["code"] == "BAD_PHOTO"
    assert _upload(account, _photo_bytes((100, 100))).json()["error"]["code"] == "BAD_PHOTO"

    stranger = make_account("photo-stranger@other.test", "Other Co")
    assert stranger.get(f"/api/v1/assets/{photo['id']}").status_code == 404
    assert stranger.get(f"/api/v1/assets/{photo['id']}/file").status_code == 404


def test_instant_brand_poster_with_template_and_chart(account):
    onboard(account)
    post_id = _post_id(account)
    response = account.post("/api/v1/creative/posters", json={
        "post_id": post_id, "template": "chart", "background": "brand", "headline": "Stock-outs by region",
        "chart": [{"label": "North", "value": 12}, {"label": "South", "value": 30}], "chart_unit": "%",
    })
    assert response.status_code == 200, response.text
    poster = response.json()["data"]
    assert poster["poster"]["template"] == "chart" and poster["poster"]["background"] == "brand"
    assert poster["poster"]["chart"][1]["value"] == 30
    assert poster["poster"]["source"] == "your data"
    png = account.get(f"/api/v1/assets/{poster['id']}/file")
    assert png.content.startswith(PNG_MAGIC)

    rerender = account.post(f"/api/v1/creative/posters/{poster['id']}/render", json={"headline": "New"})
    assert rerender.status_code == 200, rerender.text
    assert rerender.json()["data"]["poster"]["headline"] == "New"

    # Brand posters have no picture for img2img.
    edit = account.post(
        f"/api/v1/creative/posters/{poster['id']}/edit", json={"instruction": "evening light"}
    )
    assert edit.status_code == 400 and edit.json()["error"]["code"] == "NO_PICTURE"

    bad = account.post("/api/v1/creative/posters", json={"post_id": post_id, "template": "nope"})
    assert bad.status_code == 400
    ai = account.post("/api/v1/creative/posters", json={"post_id": post_id, "background": "ai"})
    assert ai.json()["error"]["code"] == "USE_GENERATE"


def test_photo_background_poster(account, make_account):
    onboard(account)
    post_id = _post_id(account)
    missing = account.post("/api/v1/creative/posters", json={"post_id": post_id, "background": "photo"})
    assert missing.json()["error"]["code"] == "PHOTO_REQUIRED"

    photo_id = _upload(account, _photo_bytes()).json()["data"]["id"]
    response = account.post("/api/v1/creative/posters", json={
        "post_id": post_id, "background_asset_id": photo_id, "template": "event",
        "headline": "Join our webinar",
    })
    assert response.status_code == 200, response.text
    poster = response.json()["data"]
    assert poster["poster"]["background"] == "photo"
    assert poster["poster"]["badge"]

    # Someone else's photo cannot be used.
    stranger = make_account("photo-thief@other.test", "Other Co")
    onboard(stranger)
    their_post = _post_id(stranger)
    stolen = stranger.post("/api/v1/creative/posters", json={
        "post_id": their_post, "background_asset_id": photo_id, "headline": "x",
    })
    assert stolen.status_code == 400


def test_edit_picture_task_creates_a_new_poster(account, make_account):
    onboard(account)
    creative = _campaign(account, headline="Forecast smarter")["creative"]["result"]
    response = account.post(
        f"/api/v1/creative/posters/{creative['asset_id']}/edit",
        json={"instruction": "make it an evening scene", "strength": 0.5},
    )
    assert response.status_code == 200, response.text
    task = wait_for_task(account, response.json()["data"]["task_id"])
    assert task["status"] == "COMPLETED", task
    result = task["result"]["agents"]["creative"]["result"]
    assert result["asset_id"] != creative["asset_id"]
    edited = account.get(f"/api/v1/assets/{result['asset_id']}").json()["data"]
    assert edited["poster"]["headline"] == "Forecast smarter"
    original = account.get(f"/api/v1/assets/{creative['asset_id']}").json()["data"]
    assert edited["background_asset_id"] and edited["background_asset_id"] != original["background_asset_id"]

    assert account.post(
        f"/api/v1/creative/posters/{creative['asset_id']}/edit", json={"instruction": "x"}
    ).status_code == 422
    stranger = make_account("edit-stranger@other.test", "Other Co")
    assert stranger.post(
        f"/api/v1/creative/posters/{creative['asset_id']}/edit", json={"instruction": "evening light"}
    ).status_code == 404

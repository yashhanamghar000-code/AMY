"""Group I: versions of a post for Instagram, X and Facebook (copy + resized poster)."""

import io

from PIL import Image

from tests.conftest import onboard
from tests.helpers import run_command


def _post(account) -> str:
    account.post("/api/v1/billing/dev/set-plan", json={"plan": "pro"})
    _, task = run_command(account, "Write a LinkedIn post about inventory")
    return task["result"]["agents"]["content"]["post_id"]


def test_versions_and_resized_poster(account, make_account):
    onboard(account)
    post_id = _post(account)

    data = account.get(f"/api/v1/content/{post_id}/adaptations").json()["data"]
    assert [v["platform"] for v in data["versions"]] == ["instagram", "x", "facebook"]
    assert data["has_poster"] is False
    x = data["versions"][1]
    assert all(len(p) <= 300 for p in x["parts"])  # 280 weighted; links shorter

    none = account.get(f"/api/v1/content/{post_id}/adaptations/instagram/poster")
    assert none.json()["error"]["code"] == "NO_POSTER"

    made = account.post("/api/v1/creative/posters", json={"post_id": post_id, "template": "quote"}).json()
    assert made["success"], made
    poster_id = account.get(f"/api/v1/content/{post_id}").json()["data"]["image_asset_id"]
    assert account.get(f"/api/v1/content/{post_id}/adaptations").json()["data"]["has_poster"] is True

    res = account.get(f"/api/v1/content/{post_id}/adaptations/instagram/poster")
    assert res.status_code == 200 and res.headers["content-type"] == "image/png"
    assert "instagram.png" in res.headers["content-disposition"]
    assert Image.open(io.BytesIO(res.content)).size == (1080, 1350)
    # The post keeps its own LinkedIn poster.
    assert account.get(f"/api/v1/content/{post_id}").json()["data"]["image_asset_id"] == poster_id

    assert account.get(f"/api/v1/content/{post_id}/adaptations/myspace/poster").status_code == 422
    stranger = make_account("versions-stranger@other.test", "Other Co")
    assert stranger.get(f"/api/v1/content/{post_id}/adaptations").status_code == 404

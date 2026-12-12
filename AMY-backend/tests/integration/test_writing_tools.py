"""Group B writing tools: variations, tone, hooks, hashtags, carousel, repurpose, brand voice (mock)."""

import io

from PIL import Image

from tests.conftest import onboard
from tests.helpers import wait_for_task
from tests.integration.test_multi_tenant import _join

SAMPLES = [
    "We shipped our forecasting update today. You asked for weekly views, so we built them.\n"
    "1. Faster refresh\n2. Clearer charts\nWhat would you add next?",
    "Most retailers plan inventory once a quarter. We think that is too slow. "
    "Here is what we learned from our pilots.",
    "Our team spent a week with store managers. You taught us more than any dashboard could. "
    "Thank you.",
]


def _post(account, topic="Demand forecasting for retailers", tone=None):
    body = {"topic": topic, **({"tone": tone} if tone else {})}
    response = account.post("/api/v1/content/generate", json=body)
    assert response.status_code == 200, response.text
    task = wait_for_task(account, response.json()["data"]["task_id"])
    return task["result"]["agents"]["content"]["post_id"]


def test_options_list_tones(account):
    onboard(account)
    data = account.get("/api/v1/content/tools/options").json()["data"]
    assert [t["id"] for t in data["tones"]] == ["professional", "friendly", "bold", "storytelling"]
    assert [s["id"] for s in data["variation_styles"]] == ["short", "story", "list"]


def test_generate_accepts_tone_and_rejects_unknown(account):
    onboard(account)
    assert _post(account, tone="bold")
    bad = account.post("/api/v1/content/generate", json={"topic": "x y", "tone": "sarcastic"})
    assert bad.status_code == 422


def test_variations_tone_and_hooks(account):
    onboard(account)
    post_id = _post(account)
    variations = account.post(
        f"/api/v1/content/{post_id}/variations", json={"tone": "friendly"}
    ).json()["data"]
    assert [v["style"] for v in variations] == ["short", "story", "list"]
    assert all(v["body"] for v in variations)
    assert "1." in variations[2]["body"]

    rewrite = account.post(f"/api/v1/content/{post_id}/rewrite", json={"tone": "bold"}).json()["data"]
    assert rewrite["tone"] == "bold" and rewrite["hook"].startswith("Hard truth")
    assert account.post(f"/api/v1/content/{post_id}/rewrite", json={}).status_code == 400

    hooks = account.post(f"/api/v1/content/{post_id}/hooks").json()["data"]
    assert len(hooks) == 5 and {h["style"] for h in hooks} >= {"question", "contrarian"}

    # Suggestions are not saved: the post is unchanged.
    post = account.get(f"/api/v1/content/{post_id}").json()["data"]
    assert not post["hook"].startswith("Hard truth")


def test_hashtag_scores_are_rule_based(account):
    onboard(account)
    post_id = _post(account)
    data = account.post(
        f"/api/v1/content/{post_id}/hashtags/score",
        json={"tags": ["#Forecasting", "#Motivation", "bad tag", "#Retail"]},
    ).json()["data"]
    scores = {s["tag"]: s for s in data["scores"]}
    assert scores["#Forecasting"]["verdict"] == "keep"
    assert scores["#Motivation"]["score"] < scores["#Forecasting"]["score"]
    assert scores["#bad tag"]["score"] == 0
    assert "not live LinkedIn reach data" in data["basis"]


def test_carousel_pdf_and_pages(account, make_account):
    onboard(account)
    post_id = _post(account)
    response = account.post(f"/api/v1/content/{post_id}/carousel", json={"slides": 6})
    assert response.status_code == 200, response.text
    asset = response.json()["data"]
    assert asset["asset_type"] == "carousel" and asset["pages"] == 6
    assert len(asset["slides"]) == 6 and "pdf" in asset["formats"]

    pdf = account.get(f"/api/v1/assets/{asset['id']}/file?format=pdf&download=true")
    assert pdf.content.startswith(b"%PDF") and "attachment" in pdf.headers["content-disposition"]
    assert pdf.content.count(b"/Type /Page") - pdf.content.count(b"/Type /Pages") == 6
    page = account.get(f"/api/v1/assets/{asset['id']}/file?page=2")
    with Image.open(io.BytesIO(page.content)) as image:
        assert image.size == (1080, 1350)
    assert account.get(f"/api/v1/assets/{asset['id']}/file?page=9").status_code == 404
    assert account.get(f"/api/v1/content/{post_id}").json()["data"]["carousel_asset_id"] == asset["id"]

    stranger = make_account("carousel@other.test", "Other Co")
    onboard(stranger, company_name="Other Co")
    assert stranger.get(f"/api/v1/assets/{asset['id']}/file?format=pdf").status_code == 404
    assert stranger.post(f"/api/v1/content/{post_id}/carousel", json={}).status_code == 404


def test_repurpose_text_and_url(account):
    onboard(account)
    text = ("Retailers that review demand every week react faster to change. " * 5).strip()
    posts = account.post(
        "/api/v1/content/repurpose", json={"text": text, "title": "Weekly planning", "count": 3}
    ).json()["data"]
    assert len(posts) == 3 and all(p["status"] == "DRAFT" for p in posts)
    assert len({p["angle"] for p in posts}) == 3

    from_url = account.post("/api/v1/content/repurpose", json={"url": "example.com/article", "count": 2})
    assert from_url.status_code == 200, from_url.text
    assert from_url.json()["data"][0]["sources_used"] == ["https://example.com/article"]

    assert account.post("/api/v1/content/repurpose", json={"text": "too short"}).status_code == 400
    assert account.post("/api/v1/content/repurpose", json={"url": "ftp://x"}).status_code == 400
    assert len(account.get("/api/v1/content").json()["data"]) == 5


def test_brand_voice_learning_is_a_proposal(account, make_account):
    onboard(account)
    response = account.post("/api/v1/workspaces/current/profile/voice", json={"samples": SAMPLES})
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["stats"]["posts"] == 3 and data["do"] and data["brand_voice"]
    corpus = " ".join(SAMPLES).lower()
    assert all(p.lower()[:40] in corpus for p in data["example_phrases"])
    # nothing saved until the user applies it
    profile = account.get("/api/v1/workspaces/current/profile").json()["data"]["profile"]
    assert profile["brand_voice"] == "Clear, practical, friendly"

    saved = account.put(
        "/api/v1/workspaces/current/profile",
        json={"brand_voice": data["brand_voice"], "voice_examples": data["example_phrases"]},
    ).json()["data"]["profile"]
    assert saved["voice_examples"] == data["example_phrases"]

    two = account.post("/api/v1/workspaces/current/profile/voice", json={"samples": SAMPLES[:2]})
    assert two.status_code == 422

    account.post("/api/v1/billing/dev/set-plan", json={"plan": "pro"})
    viewer = _join(make_account, account, "voice-viewer@acme.test", "viewer")
    denied = viewer.post("/api/v1/workspaces/current/profile/voice", json={"samples": SAMPLES})
    assert denied.status_code == 403
    assert viewer.post("/api/v1/content/repurpose", json={"url": "example.com"}).status_code == 403

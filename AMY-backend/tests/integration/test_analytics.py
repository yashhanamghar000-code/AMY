"""Group F analytics: recorded results only, A/B poster tests, tenant isolation."""

from tests.conftest import onboard
from tests.helpers import run_command


def _publish(account, topic, **metrics):
    _, task = run_command(account, f"Write a LinkedIn post about {topic}")
    post_id = task["result"]["agents"]["content"]["post_id"]
    account.post(f"/api/v1/content/{post_id}/approve")
    assert account.post(f"/api/v1/linkedin/publish/{post_id}").status_code == 200
    if metrics:
        assert account.post(f"/api/v1/content/{post_id}/metrics", json=metrics).status_code == 200
    return post_id


def test_dashboard_and_insights_from_recorded_results(account, make_account):
    onboard(account)
    account.post("/api/v1/billing/dev/set-plan", json={"plan": "pro"})
    empty = account.get("/api/v1/analytics/overview?timezone=Europe/Berlin").json()["data"]
    assert (
        empty["measured_posts"] == 0
        and empty["avg_engagement"] is None
        and "not connected" in empty["source"]
    )
    ids = [
        _publish(account, f"inventory tip {i}", reactions=10 * (i + 1), impressions=1000) for i in range(5)
    ]
    _publish(account, "pricing")  # no results recorded
    data = account.get("/api/v1/analytics/overview?timezone=Europe/Berlin").json()["data"]
    assert data["published_posts"] == 6 and data["measured_posts"] == 5
    assert data["top_posts"][0]["id"] == ids[4] and data["engagement_rate"] == 3.0
    assert len(data["unmeasured_posts"]) == 1
    insights = account.get("/api/v1/analytics/insights").json()["data"]
    assert insights["basis"] == "your_data" and insights["measured_posts"] == 5
    assert {d["key"] for d in insights["dimensions"]} >= {"visual", "length", "hook", "weekday"}

    stranger = make_account("analytics-stranger@other.test", "Other Co")
    assert stranger.get("/api/v1/analytics/overview").json()["data"]["published_posts"] == 0


def test_ab_poster_test_with_a_copy(account, make_account):
    onboard(account)
    account.post("/api/v1/billing/dev/set-plan", json={"plan": "pro"})
    post_a = _publish(account, "warehouse robots")
    created = account.post("/api/v1/analytics/experiments", json={"post_a": post_a})
    assert created.status_code == 200, created.text
    exp = created.json()["data"]
    copy_id = exp["variants"]["b"]["id"]
    copy = account.get(f"/api/v1/content/{copy_id}").json()["data"]
    assert copy["status"] == "DRAFT" and copy["variant_of"] == post_a and copy["title"].endswith("(B)")
    assert copy.get("image_asset_id") is None and exp["verdict"] == "waiting"

    account.post(f"/api/v1/content/{copy_id}/approve")
    account.post(f"/api/v1/linkedin/publish/{copy_id}")
    account.post(f"/api/v1/content/{post_a}/metrics", json={"reactions": 80, "impressions": 1000})
    account.post(f"/api/v1/content/{copy_id}/metrics", json={"reactions": 30, "impressions": 1000})
    listed = account.get("/api/v1/analytics/experiments").json()["data"][0]
    assert listed["verdict"] == "winner" and listed["winner"] == "a"

    same = account.post("/api/v1/analytics/experiments", json={"post_a": post_a, "post_b": post_a})
    assert same.json()["error"]["code"] == "SAME_POST"
    stranger = make_account("ab-stranger@other.test", "Other Co")
    assert stranger.get("/api/v1/analytics/experiments").json()["data"] == []
    assert stranger.post("/api/v1/analytics/experiments", json={"post_a": post_a}).status_code == 404
    assert stranger.delete(f"/api/v1/analytics/experiments/{exp['id']}").status_code == 404
    assert account.delete(f"/api/v1/analytics/experiments/{exp['id']}").status_code == 200

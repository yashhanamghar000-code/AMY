from datetime import datetime, timezone

from app.services import analytics_service as a

NOW = datetime(2026, 6, 10, 12, tzinfo=timezone.utc).timestamp()  # a Wednesday


def _post(
    i, engagement, *, poster=None, impressions=None, hook="Statement.", published=True, days_ago=1, **extra
):
    metrics = {"reactions": engagement, "comments": 0, "reposts": 0}
    if impressions:
        metrics["impressions"] = impressions
    return {
        "id": f"p{i}",
        "title": f"Post {i}",
        "status": "PUBLISHED" if published else "DRAFT",
        "published_at": NOW - days_ago * 86400,
        "hook": hook,
        "body": "word " * 50,
        "hashtags": ["#a"],
        "image_asset_id": poster,
        "metrics": metrics if published else None,
        **extra,
    }


ASSETS = {"img1": {"id": "img1", "poster": {"layout": "key_number"}}}


def test_overview_totals_rate_weeks_and_top_posts():
    posts = [
        _post(1, 10, impressions=500),
        _post(2, 30, impressions=500, days_ago=8),
        _post(3, 0, published=False),
    ]
    posts.append({"id": "p4", "status": "PUBLISHED", "published_at": NOW - 86400, "metrics": None})
    data = a.overview(posts, ASSETS, "UTC", now=NOW)
    assert data["published_posts"] == 3 and data["measured_posts"] == 2
    assert data["totals"]["reactions"] == 40 and data["engagement_rate"] == 4.0
    assert data["avg_engagement"] == 20.0
    assert [p["id"] for p in data["top_posts"]] == ["p2", "p1"]
    assert [p["id"] for p in data["unmeasured_posts"]] == ["p4"]
    assert len(data["weeks"]) == a.WEEKS and sum(w["published"] for w in data["weeks"]) == 3
    assert data["weeks"][-1]["engagement"] == 10 and data["weeks"][-2]["engagement"] == 30


def test_insights_need_enough_posts():
    data = a.insights([_post(i, 5) for i in range(4)], ASSETS, "UTC")
    assert data["basis"] == "not_enough" and data["findings"] == [] and "you have 4" in data["note"]


def test_insights_call_out_only_clear_groups():
    posts = [
        _post(1, 30, poster="img1"),
        _post(2, 34, poster="img1"),
        _post(3, 8),
        _post(4, 10),
        _post(5, 12, hook="Why?"),
        _post(6, 9, hook="How?"),
    ]
    data = a.insights(posts, ASSETS, "UTC")
    assert data["basis"] == "your_data" and data["avg_engagement"] == 17.2
    visual = next(d for d in data["dimensions"] if d["key"] == "visual")
    assert visual["groups"][0] == {
        "value": "poster: key_number",
        "posts": 2,
        "avg_engagement": 32.0,
        "vs_average": 86,
    }
    texts = [f["text"] for f in data["findings"]]
    assert texts[0].startswith("Visual: posts with poster: key_number got 86% more engagement")
    # Question hooks are below average: no finding for them.
    assert not any("question hook" in t for t in texts)


def test_ab_verdicts():
    exp = {"id": "e1", "post_a": "p1", "post_b": "p2"}
    waiting = a.experiment_result(exp, _post(1, 5), _post(2, 0, published=False), ASSETS)
    assert waiting["verdict"] == "waiting"
    strong = a.experiment_result(exp, _post(1, 90, impressions=1000), _post(2, 40, impressions=1000), ASSETS)
    assert strong["verdict"] == "winner" and strong["winner"] == "a" and strong["confidence"] == "95%"
    close = a.experiment_result(exp, _post(1, 42, impressions=1000), _post(2, 40, impressions=1000), ASSETS)
    assert close["verdict"] == "too_close" and close["winner"] is None
    leaning = a.experiment_result(exp, _post(1, 4), _post(2, 20), ASSETS)
    assert (
        leaning["verdict"] == "leaning" and leaning["winner"] == "b" and "only indicative" in leaning["note"]
    )
    assert a.experiment_result(exp, _post(1, 4), None, ASSETS)["verdict"] == "missing"

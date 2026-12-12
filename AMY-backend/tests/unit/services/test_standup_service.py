from datetime import datetime, timezone

from app.services import standup_service as s

NOW = datetime(2026, 6, 10, 9, tzinfo=timezone.utc).timestamp()
H = 3600


def _build(**kw):
    base = dict(
        tasks=[], posts=[], scheduled=[], trend_scans=[], watches=[], reports=[], tz_name="UTC", now=NOW
    )
    return s.build(**{**base, **kw})


def test_quiet_workspace_suggests_planning_and_trends():
    data = _build()
    assert data["summary"] == "Nothing finished since yesterday. No post scheduled today."
    assert [x["id"] for x in data["suggestions"]] == ["plan", "trends"]
    assert data["suggestions"][0]["command"] == "Plan 1 week of posts"


def test_summary_and_suggestions_from_records():
    tasks = [
        {"status": "COMPLETED", "task_type": "CONTENT_GENERATION", "created_at": NOW - 2 * H},
        {"status": "COMPLETED", "task_type": "CONTENT_GENERATION", "created_at": NOW - 3 * H},
        {"status": "COMPLETED", "task_type": "RESEARCH", "created_at": NOW - 5 * H},
        {"status": "COMPLETED", "task_type": "RESEARCH", "created_at": NOW - 30 * H},  # older than a day
        {"status": "FAILED", "task_type": "RESEARCH", "created_at": NOW - H},
    ]
    posts = [
        {"status": "REVIEW", "title": "A"},
        {"status": "APPROVED", "title": "B"},
        {"status": "PUBLISHED", "published_at": NOW - 4 * H, "metrics": {"reactions": 1}},
        {"status": "PUBLISHED", "published_at": NOW - 5 * 24 * H},  # no results recorded
    ]
    scheduled = [
        {
            "status": "SCHEDULED",
            "post_id": "p9",
            "post_title": "Today",
            "scheduled_at": "2026-06-10T15:00:00+00:00",
        },
        {
            "status": "SCHEDULED",
            "post_id": "p8",
            "post_title": "Tomorrow",
            "scheduled_at": "2026-06-11T15:00:00+00:00",
        },
    ]
    data = _build(
        tasks=tasks,
        posts=posts,
        scheduled=scheduled,
        trend_scans=[{"created_at": NOW - H}],
        watches=[{"id": "w"}],
        reports=[{"created_at": NOW - 8 * 24 * H}],
    )
    assert data["summary"] == (
        "Since yesterday: 2 post drafts, 1 research finished, 1 post published. "
        "Waiting: 1 post to review, 1 approved post to schedule. Today: 1 post scheduled."
    )
    assert data["today"] == [{"post_id": "p9", "title": "Today", "scheduled_at": "2026-06-10T15:00:00+00:00"}]
    assert [x["id"] for x in data["suggestions"]] == [
        "failed",
        "review",
        "schedule",
        "competitors",
        "results",
    ]
    assert data["waiting"]["review_titles"] == ["A"]


def test_today_uses_the_viewer_time_zone():
    # 23:30 UTC on June 10 is already June 11 in Berlin.
    item = {
        "status": "SCHEDULED",
        "post_id": "p",
        "post_title": "Late",
        "scheduled_at": "2026-06-10T23:30:00+00:00",
    }
    assert _build(scheduled=[item], tz_name="UTC")["today"]
    assert _build(scheduled=[item], tz_name="Europe/Berlin")["today"] == []

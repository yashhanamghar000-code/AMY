from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from app.orchestrator.executor import plan_input_from_command
from app.orchestrator.router import CommandRouter
from app.services import planning_service as ps

NOW = datetime(2026, 3, 25, 12, 0, tzinfo=timezone.utc)  # Wednesday


def test_plan_slots_use_local_time_and_skip_today():
    slots = ps.plan_slots(2, [1, 3], "09:00", "America/New_York", now=NOW)
    local = [s.astimezone(ZoneInfo("America/New_York")) for s in slots]
    assert [d.strftime("%a %d") for d in local] == ["Thu 26", "Tue 31", "Thu 02", "Tue 07"]
    assert all((d.hour, d.minute) == (9, 0) for d in local)
    with pytest.raises(ValueError):
        ps.plan_slots(0, [1], "09:00", "UTC")
    with pytest.raises(ValueError):
        ps.plan_slots(1, [], "09:00", "UTC")
    with pytest.raises(ValueError):
        ps.plan_slots(1, [1], "9am", "UTC")


def test_next_run_weekly_monthly_daily_and_dst():
    weekly = {"frequency": "weekly", "weekday": 0, "time": "08:00", "timezone": "Europe/Berlin"}
    first = ps.next_run(weekly, NOW)
    assert first.astimezone(ZoneInfo("Europe/Berlin")).strftime("%a %d %H:%M") == "Mon 30 08:00"
    # Berlin moved to summer time on 29 March: 08:00 local is now 06:00 UTC.
    assert first.hour == 6
    monthly = {"frequency": "monthly", "day": 1, "time": "07:30", "timezone": "UTC"}
    assert ps.next_run(monthly, NOW) == datetime(2026, 4, 1, 7, 30, tzinfo=timezone.utc)
    daily = {"frequency": "daily", "time": "12:00", "timezone": "UTC"}
    assert ps.next_run(daily, NOW) == datetime(2026, 3, 26, 12, 0, tzinfo=timezone.utc)  # strictly after


def test_rotate_pillars_least_used_first():
    profile = {"content_pillars": ["A", "B", "C"]}
    posts = [
        {"pillar": "A", "created_at": 1},
        {"pillar": "A", "created_at": 3},
        {"pillar": "B", "created_at": 2},
    ]
    assert ps.rotate_pillars(profile, posts, 5) == ["C", "B", "A", "C", "B"]
    with pytest.raises(ValueError):
        ps.rotate_pillars({"content_pillars": []}, [], 1)


def test_best_times_needs_enough_measured_posts():
    base = datetime(2026, 3, 24, 8, 0, tzinfo=timezone.utc).timestamp()  # Tuesday
    posts = [
        {"status": "PUBLISHED", "published_at": base + i * 86400, "metrics": {"reactions": 10 * (i + 1)}}
        for i in range(4)
    ]
    assert ps.best_times(posts, "UTC")["basis"] == "general"
    posts.append({"status": "PUBLISHED", "published_at": base, "metrics": {"reactions": 50, "comments": 5}})
    data = ps.best_times(posts, "UTC")
    assert data["basis"] == "your_data"
    assert data["weekdays"][0]["label"] in {"Tuesday", "Friday"}
    assert data["times"] == [{"label": "early morning (before 9)", "posts": 5, "avg_engagement": 31.0}]


def test_router_and_command_parsing():
    router = CommandRouter()
    assert router.classify("Plan 4 weeks of posts") == "CONTENT_PLAN"
    assert router.classify("plan next month with posters") == "CONTENT_PLAN"
    assert router.classify("make a content calendar") == "CONTENT_PLAN"
    assert router.classify("write a post about planning") == "CONTENT_GENERATION"
    assert plan_input_from_command("Plan four weeks of posts with posters")["weeks"] == 4
    assert plan_input_from_command("plan next month")["weeks"] == 4
    assert plan_input_from_command("plan 2 weeks")["with_posters"] is False


async def test_mock_topics_rotate_angles():
    topics = await ps.plan_topics({}, ["A", "B", "A"], mock=True)
    assert topics == ["A: practical tips", "B: practical tips", "A: a common mistake and the fix"]

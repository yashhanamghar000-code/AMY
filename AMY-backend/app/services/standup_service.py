"""Daily standup (H36): what happened since yesterday, what waits, what is due today,
and a few suggested next tasks. Built only from the workspace's own records; no model,
nothing invented."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Any

from app.services.planning_service import zone

DAY = 86400
MAX_SUGGESTIONS = 5
INTENT_WORDS = {
    "RESEARCH": "research",
    "COMPETITOR_RESEARCH": "competitor research",
    "KEYWORD_RESEARCH": "keyword research",
    "CONTENT_GENERATION": "post draft",
    "CREATIVE_GENERATION": "image",
    "CAMPAIGN": "campaign",
    "CONTENT_PLAN": "content plan",
    "TREND_SCAN": "trend radar",
    "COMPETITOR_WATCH": "competitor watch",
}


def _ts(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return (moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)).timestamp()


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def build(
    *,
    tasks: list[dict],
    posts: list[dict],
    scheduled: list[dict],
    trend_scans: list[dict],
    watches: list[dict],
    reports: list[dict],
    tz_name: str | None,
    now: float | None = None,
) -> dict[str, Any]:
    now = now or time.time()
    tz = zone(tz_name)
    local_now = datetime.fromtimestamp(now, timezone.utc).astimezone(tz)
    day_start = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
    day_end = day_start + timedelta(days=1)
    since = now - DAY

    done = [t for t in tasks if t.get("status") == "COMPLETED" and (_ts(t.get("created_at")) or 0) >= since]
    failed = [t for t in tasks if t.get("status") == "FAILED" and (_ts(t.get("created_at")) or 0) >= since]
    published = [
        p for p in posts if p.get("status") == "PUBLISHED" and (_ts(p.get("published_at")) or 0) >= since
    ]
    review = [p for p in posts if p.get("status") == "REVIEW"]
    approved = [p for p in posts if p.get("status") == "APPROVED"]
    drafts = [p for p in posts if p.get("status") == "DRAFT"]
    today_items = sorted(
        (
            s
            for s in scheduled
            if s.get("status") == "SCHEDULED"
            and day_start.timestamp() <= (_ts(s.get("scheduled_at")) or 0) < day_end.timestamp()
        ),
        key=lambda s: _ts(s.get("scheduled_at")) or 0,
    )
    week_ahead = now + 7 * DAY
    upcoming = [
        s
        for s in scheduled
        if s.get("status") == "SCHEDULED" and now <= (_ts(s.get("scheduled_at")) or 0) <= week_ahead
    ]
    planned_soon = [
        p
        for p in posts
        if p.get("status") in {"DRAFT", "REVIEW", "APPROVED"}
        and now <= (_ts(p.get("planned_at")) or 0) <= week_ahead
    ]
    unmeasured = [
        p
        for p in posts
        if p.get("status") == "PUBLISHED"
        and not p.get("metrics")
        and (_ts(p.get("published_at")) or now) <= now - 2 * DAY
    ]

    by_intent: dict[str, int] = {}
    for task in done:
        word = INTENT_WORDS.get(str(task.get("task_type")), "task")
        by_intent[word] = by_intent.get(word, 0) + 1

    suggestions: list[dict[str, Any]] = []

    def suggest(key: str, text: str, *, command: str | None = None, link: str | None = None) -> None:
        suggestions.append({"id": key, "text": text, "command": command, "link": link})

    if failed:
        suggest("failed", f"Look at {_plural(len(failed), 'task')} that failed since yesterday.", link="/")
    if review:
        suggest("review", f"Review {_plural(len(review), 'post')} waiting for approval.", link="/posts")
    if approved:
        suggest("schedule", f"Schedule or publish {_plural(len(approved), 'approved post')}.", link="/posts")
    if not upcoming and not planned_soon:
        suggest(
            "plan",
            "Nothing is planned for the next 7 days: plan next week's posts.",
            command="Plan 1 week of posts",
        )
    last_scan = max((_ts(s.get("created_at")) or 0 for s in trend_scans), default=0)
    if now - last_scan > DAY:
        suggest("trends", "Scan today's news for post ideas.", command="Run the trend radar")
    last_report = max((_ts(r.get("created_at")) or 0 for r in reports), default=0)
    if watches and now - last_report > 7 * DAY:
        suggest(
            "competitors",
            "Check what your watched competitors published.",
            command="Run the competitor watch",
        )
    if unmeasured:
        suggest(
            "results",
            f"Record the results of {_plural(len(unmeasured), 'published post')}.",
            link="/analytics",
        )

    parts = []
    if done or published:
        made = ", ".join(_plural(n, w) for w, n in sorted(by_intent.items(), key=lambda kv: -kv[1]))
        parts.append(
            f"Since yesterday: {made or 'no tasks'} finished"
            + (f", {_plural(len(published), 'post')} published" if published else "")
            + "."
        )
    else:
        parts.append("Nothing finished since yesterday.")
    waiting = [
        x
        for x in (
            _plural(len(review), "post") + " to review" if review else "",
            _plural(len(approved), "approved post") + " to schedule" if approved else "",
            _plural(len(drafts), "draft") if drafts else "",
        )
        if x
    ]
    if waiting:
        parts.append("Waiting: " + ", ".join(waiting) + ".")
    parts.append(
        f"Today: {_plural(len(today_items), 'post')} scheduled."
        if today_items
        else "No post scheduled today."
    )

    return {
        "date": day_start.date().isoformat(),
        "timezone": str(tz),
        "summary": " ".join(parts),
        "done": {
            "tasks": len(done),
            "by_type": by_intent,
            "published": len(published),
            "failed": len(failed),
        },
        "waiting": {
            "review": len(review),
            "approved": len(approved),
            "drafts": len(drafts),
            "review_titles": [p.get("title") or p.get("topic") or "Post" for p in review[:5]],
        },
        "today": [
            {
                "post_id": s.get("post_id"),
                "title": s.get("post_title") or "Post",
                "scheduled_at": s.get("scheduled_at"),
            }
            for s in today_items
        ],
        "suggestions": suggestions[:MAX_SUGGESTIONS],
    }

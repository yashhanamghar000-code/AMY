"""
Content planning: posting slots, pillar rotation, topic ideas and posting-time guidance.

* Slots are real dates in the workspace's chosen time zone, stored as UTC.
* Pillar rotation picks the pillars used least (then longest ago) in recent posts.
* Posting-time guidance comes only from engagement numbers the team recorded
  for published posts; with too few of them the answer is clearly labelled
  general guidance and contains no invented statistics.
"""

import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.services.writing_service import STR, _json, _obj

WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MAX_WEEKS = 8
MIN_POSTS_FOR_TIMES = 5
RECENT_POSTS = 40
_TIME = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")

ANGLES = (
    "practical tips",
    "a common mistake and the fix",
    "a lesson from our work",
    "what is changing this year",
    "a question for the community",
    "behind the scenes",
)


def zone(name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(str(name or "UTC"))
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("Unknown time zone.") from exc


def parse_time(value: str) -> tuple[int, int]:
    match = _TIME.match(str(value or "").strip())
    if not match:
        raise ValueError("Use a time like 09:00.")
    return int(match.group(1)), int(match.group(2))


def plan_slots(
    weeks: int,
    weekdays: list[int],
    at: str,
    tz_name: str | None,
    now: datetime | None = None,
) -> list[datetime]:
    """Posting times (UTC) for the next ``weeks`` weeks on ``weekdays`` (0 = Monday)."""

    if not 1 <= weeks <= MAX_WEEKS:
        raise ValueError(f"Plan 1 to {MAX_WEEKS} weeks.")
    days = sorted({int(d) for d in weekdays if 0 <= int(d) <= 6})
    if not days:
        raise ValueError("Choose at least one weekday.")
    hour, minute = parse_time(at)
    tz = zone(tz_name)
    now = now or datetime.now(timezone.utc)
    local_now = now.astimezone(tz)
    start = local_now.date() + timedelta(days=1)  # from tomorrow
    slots = []
    for offset in range(weeks * 7):
        day = start + timedelta(days=offset)
        if day.weekday() in days:
            local = datetime(day.year, day.month, day.day, hour, minute, tzinfo=tz)
            slots.append(local.astimezone(timezone.utc))
    return slots


# ---------------------------------------------------------------------------
# D19 pillar rotation
# ---------------------------------------------------------------------------


def pillars_of(profile: dict[str, Any]) -> list[str]:
    pillars = [str(p).strip() for p in profile.get("content_pillars") or [] if str(p).strip()]
    return list(dict.fromkeys(pillars))[:12]


def pillar_usage(profile: dict[str, Any], posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """How often each pillar was used in recent posts (posts carry ``pillar``)."""

    usage = {p: {"pillar": p, "posts": 0, "last_used_at": None} for p in pillars_of(profile)}
    for post in posts[-RECENT_POSTS:]:
        entry = usage.get(str(post.get("pillar") or ""))
        if entry:
            entry["posts"] += 1
            created = post.get("created_at")
            if created and (entry["last_used_at"] is None or created > entry["last_used_at"]):
                entry["last_used_at"] = created
    return list(usage.values())


def rotate_pillars(profile: dict[str, Any], posts: list[dict[str, Any]], count: int) -> list[str]:
    """``count`` pillars: least used first, then the longest unused; then round robin."""

    usage = pillar_usage(profile, posts)
    if not usage:
        raise ValueError("Add content pillars in Settings → Company first (e.g. tips, customer stories).")
    ordered = sorted(
        enumerate(usage), key=lambda item: (item[1]["posts"], item[1]["last_used_at"] or 0, item[0])
    )
    names = [entry["pillar"] for _, entry in ordered]
    return [names[i % len(names)] for i in range(count)]


# ---------------------------------------------------------------------------
# Topic ideas for the plan
# ---------------------------------------------------------------------------


async def plan_topics(profile: dict[str, Any], pillars: list[str], mock: bool) -> list[str]:
    """One concrete post topic per slot, in the slot's pillar."""

    if mock:
        seen: dict[str, int] = {}
        topics = []
        for pillar in pillars:
            n = seen.get(pillar, 0)
            seen[pillar] = n + 1
            topics.append(f"{pillar}: {ANGLES[n % len(ANGLES)]}")
        return topics
    schema = _obj({"topics": {"type": "array", "items": _obj({"pillar": STR, "topic": STR})}})
    slots = "\n".join(f"{i + 1}. {p}" for i, p in enumerate(pillars))
    data = await _json(
        profile,
        "Suggest one specific LinkedIn post topic for each numbered slot, in that slot's content pillar. "
        "Topics must differ from each other, fit the company and stay under 15 words. Do not invent "
        f"statistics or customer names. Return exactly {len(pillars)} topics in order.\n\nSLOTS:\n{slots}",
        "content_plan_topics",
        schema,
    )
    topics = [" ".join(str((t or {}).get("topic", "")).split())[:200] for t in data.get("topics") or []]
    # Keep the plan complete even if the model returned fewer topics.
    return [
        topics[i] if i < len(topics) and topics[i] else f"{pillar}: {ANGLES[i % len(ANGLES)]}"
        for i, pillar in enumerate(pillars)
    ]


# ---------------------------------------------------------------------------
# D20 posting-time guidance
# ---------------------------------------------------------------------------

GENERAL_GUIDANCE = (
    "General guidance, not measured from your posts: business audiences on LinkedIn are often "
    "active on weekday mornings (Tuesday to Thursday, about 8–10 am in their time zone). "
    "Record the results of your published posts and AMY will base this on your own numbers."
)


def engagement(metrics: dict[str, Any]) -> int:
    return sum(int(metrics.get(k) or 0) for k in ("reactions", "comments", "reposts"))


def _block(hour: int) -> str:
    if hour < 9:
        return "early morning (before 9)"
    if hour < 12:
        return "morning (9–12)"
    if hour < 15:
        return "early afternoon (12–15)"
    if hour < 18:
        return "late afternoon (15–18)"
    return "evening (after 18)"


def best_times(posts: list[dict[str, Any]], tz_name: str | None) -> dict[str, Any]:
    tz = zone(tz_name)
    published = [p for p in posts if p.get("status") == "PUBLISHED" and p.get("published_at")]
    measured = [p for p in published if isinstance(p.get("metrics"), dict)]

    def local(post: dict[str, Any]) -> datetime:
        return datetime.fromtimestamp(float(post["published_at"]), timezone.utc).astimezone(tz)

    history: dict[str, int] = {}
    for post in published:
        day = WEEKDAYS[local(post).weekday()]
        history[day] = history.get(day, 0) + 1

    result: dict[str, Any] = {
        "timezone": str(tz),
        "published_posts": len(published),
        "measured_posts": len(measured),
        "needed": MIN_POSTS_FOR_TIMES,
        "history": [{"weekday": d, "posts": history[d]} for d in WEEKDAYS if d in history],
    }
    if len(measured) < MIN_POSTS_FOR_TIMES:
        return {**result, "basis": "general", "note": GENERAL_GUIDANCE, "weekdays": [], "times": []}

    def group(key) -> list[dict[str, Any]]:
        buckets: dict[str, list[int]] = {}
        for post in measured:
            buckets.setdefault(key(local(post)), []).append(engagement(post["metrics"]))
        rows = [
            {"label": label, "posts": len(values), "avg_engagement": round(sum(values) / len(values), 1)}
            for label, values in buckets.items()
        ]
        return sorted(rows, key=lambda r: (-r["avg_engagement"], -r["posts"]))

    return {
        **result,
        "basis": "your_data",
        "note": (
            f"Based on {len(measured)} of your published posts (reactions + comments + reposts you "
            "recorded). Small samples can mislead: treat this as a hint, not a rule."
        ),
        "weekdays": group(lambda d: WEEKDAYS[d.weekday()]),
        "times": group(lambda d: _block(d.hour)),
    }


def clean_metrics(values: dict[str, Any]) -> dict[str, Any]:
    metrics = {k: max(0, int(values.get(k) or 0)) for k in ("reactions", "comments", "reposts")}
    if values.get("impressions") is not None:
        metrics["impressions"] = max(0, int(values["impressions"]))
    metrics["recorded_at"] = time.time()
    return metrics


# ---------------------------------------------------------------------------
# D21 recurring schedule
# ---------------------------------------------------------------------------

FREQUENCIES = ("daily", "weekly", "monthly")


def next_run(item: dict[str, Any], after: datetime) -> datetime:
    """Next run strictly after ``after`` (UTC) for a daily / weekly / monthly rule."""

    tz = zone(item.get("timezone"))
    hour, minute = parse_time(str(item.get("time") or "09:00"))
    local_after = after.astimezone(tz)
    frequency = item.get("frequency")
    for offset in range(0, 400):
        day = local_after.date() + timedelta(days=offset)
        if frequency == "weekly" and day.weekday() != int(item.get("weekday") or 0):
            continue
        if frequency == "monthly" and day.day != int(item.get("day") or 1):
            continue
        candidate = datetime(day.year, day.month, day.day, hour, minute, tzinfo=tz).astimezone(timezone.utc)
        if candidate > after:
            return candidate
    raise ValueError("Could not work out the next run.")  # pragma: no cover

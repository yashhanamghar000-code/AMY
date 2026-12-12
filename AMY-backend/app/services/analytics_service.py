"""Analytics from results recorded in AMY (Group F).

Only numbers the team typed in for published posts (``POST /content/{id}/metrics``)
are used: AMY does not read LinkedIn's analytics API (it needs LinkedIn app
approval and extra scopes, see MIGRATION_PROGRESS). Nothing here calls a model
and nothing is estimated: small samples are labelled as such.
"""

from __future__ import annotations

import math
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from app.services.planning_service import WEEKDAYS, engagement, zone

MIN_POSTS_FOR_INSIGHTS = 5
MIN_GROUP = 2
LIFT_THRESHOLD = 0.2  # a group must be ≥ 20 % above the average to be called out
WEEKS = 12
Z_95 = 1.96
SOURCE_NOTE = "Results typed in by your team for published posts. LinkedIn's analytics API is not connected."


def _measured(posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [p for p in posts if p.get("status") == "PUBLISHED" and isinstance(p.get("metrics"), dict)]


def _rate(metrics: dict[str, Any]) -> float | None:
    impressions = int(metrics.get("impressions") or 0)
    return round(100 * engagement(metrics) / impressions, 2) if impressions > 0 else None


def _words(post: dict[str, Any]) -> int:
    return len(f"{post.get('hook') or ''} {post.get('body') or ''}".split())


def post_row(post: dict[str, Any], assets: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    metrics = post.get("metrics") or {}
    asset = (assets or {}).get(post.get("image_asset_id") or "")
    return {
        "id": post["id"],
        "title": post.get("title") or post.get("topic") or "Untitled post",
        "status": post.get("status"),
        "published_at": post.get("published_at"),
        "image_asset_id": post.get("image_asset_id"),
        "layout": ((asset or {}).get("poster") or {}).get("layout"),
        "metrics": {k: metrics.get(k) for k in ("reactions", "comments", "reposts", "impressions")}
        if metrics
        else None,
        "engagement": engagement(metrics) if metrics else None,
        "engagement_rate": _rate(metrics) if metrics else None,
    }


def overview(
    posts: list[dict[str, Any]],
    assets: dict[str, dict[str, Any]],
    tz_name: str | None,
    now: float | None = None,
) -> dict[str, Any]:
    tz = zone(tz_name)
    published = [p for p in posts if p.get("status") == "PUBLISHED"]
    measured = _measured(posts)
    totals = {
        k: sum(int((p["metrics"]).get(k) or 0) for p in measured)
        for k in ("reactions", "comments", "reposts", "impressions")
    }
    with_impressions = [p for p in measured if int(p["metrics"].get("impressions") or 0) > 0]
    rate = None
    if with_impressions:
        rate = round(
            100
            * sum(engagement(p["metrics"]) for p in with_impressions)
            / sum(int(p["metrics"]["impressions"]) for p in with_impressions),
            2,
        )

    # Weekly series in the viewer's zone (weeks start Monday), last WEEKS weeks.
    today = datetime.fromtimestamp(now or time.time(), timezone.utc).astimezone(tz).date()
    first = today - timedelta(days=today.weekday() + 7 * (WEEKS - 1))
    weeks = [
        {
            "week_start": (first + timedelta(weeks=i)).isoformat(),
            "published": 0,
            "engagement": 0,
            "measured": 0,
        }
        for i in range(WEEKS)
    ]
    for post in published:
        if not post.get("published_at"):
            continue
        day = datetime.fromtimestamp(float(post["published_at"]), timezone.utc).astimezone(tz).date()
        index = (day - first).days // 7
        if 0 <= index < WEEKS:
            weeks[index]["published"] += 1
            if isinstance(post.get("metrics"), dict):
                weeks[index]["measured"] += 1
                weeks[index]["engagement"] += engagement(post["metrics"])

    rows = [post_row(p, assets) for p in measured]
    rows.sort(key=lambda r: (-(r["engagement"] or 0), -(float(r["published_at"] or 0))))
    return {
        "timezone": str(tz),
        "published_posts": len(published),
        "measured_posts": len(measured),
        "unmeasured_posts": [
            post_row(p, assets) for p in published if not isinstance(p.get("metrics"), dict)
        ][:20],
        "totals": totals,
        "avg_engagement": round(sum(engagement(p["metrics"]) for p in measured) / len(measured), 1)
        if measured
        else None,
        "engagement_rate": rate,
        "weeks": weeks,
        "top_posts": rows[:5],
        "posts": rows,
        "source": SOURCE_NOTE,
    }


# ---------------------------------------------------------------------------
# What works best
# ---------------------------------------------------------------------------


def _length(post: dict[str, Any], _assets) -> str:
    words = _words(post)
    return (
        "short (< 120 words)"
        if words < 120
        else "medium (120–250 words)"
        if words <= 250
        else "long (> 250 words)"
    )


def _visual(post: dict[str, Any], assets) -> str:
    asset = assets.get(post.get("image_asset_id") or "")
    if not asset:
        return "text only"
    layout = (asset.get("poster") or {}).get("layout")
    return f"poster: {layout}" if layout else "with picture"


def _hashtags(post: dict[str, Any], _assets) -> str:
    count = len(post.get("hashtags") or [])
    return "0–2 hashtags" if count <= 2 else "3–5 hashtags" if count <= 5 else "6+ hashtags"


def _hook(post: dict[str, Any], _assets) -> str:
    return "question hook" if str(post.get("hook") or "").strip().endswith("?") else "statement hook"


DIMENSIONS: dict[str, tuple[str, Any]] = {
    "pillar": ("Content pillar", lambda p, _a: p.get("pillar") or None),
    "content_type": ("Post type", lambda p, _a: p.get("content_type") or None),
    "tone": ("Tone", lambda p, _a: p.get("tone") or None),
    "visual": ("Visual", _visual),
    "length": ("Length", _length),
    "hashtags": ("Hashtags", _hashtags),
    "hook": ("Hook", _hook),
}


def insights(
    posts: list[dict[str, Any]], assets: dict[str, dict[str, Any]], tz_name: str | None
) -> dict[str, Any]:
    tz = zone(tz_name)
    measured = _measured(posts)
    result: dict[str, Any] = {
        "measured_posts": len(measured),
        "needed": MIN_POSTS_FOR_INSIGHTS,
        "dimensions": [],
        "findings": [],
    }
    if len(measured) < MIN_POSTS_FOR_INSIGHTS:
        return {
            **result,
            "basis": "not_enough",
            "note": f"Record the results of at least {MIN_POSTS_FOR_INSIGHTS} published posts "
            f"(you have {len(measured)}). AMY then compares what your posts have in common.",
        }

    average = sum(engagement(p["metrics"]) for p in measured) / len(measured)
    dims = dict(DIMENSIONS)
    dims["weekday"] = (
        "Weekday",
        lambda p, _a: (
            WEEKDAYS[datetime.fromtimestamp(float(p["published_at"]), timezone.utc).astimezone(tz).weekday()]
            if p.get("published_at")
            else None
        ),
    )

    for key, (label, pick) in dims.items():
        buckets: dict[str, list[int]] = {}
        for post in measured:
            value = pick(post, assets)
            if value:
                buckets.setdefault(str(value), []).append(engagement(post["metrics"]))
        groups = [
            {
                "value": value,
                "posts": len(values),
                "avg_engagement": round(sum(values) / len(values), 1),
                "vs_average": round((sum(values) / len(values) - average) / average * 100) if average else 0,
            }
            for value, values in buckets.items()
        ]
        groups.sort(key=lambda g: (-g["avg_engagement"], -g["posts"]))
        comparable = [g for g in groups if g["posts"] >= MIN_GROUP]
        result["dimensions"].append({"key": key, "label": label, "groups": groups})
        if len(comparable) >= 2 and average > 0:
            best = comparable[0]
            if best["vs_average"] >= LIFT_THRESHOLD * 100:
                result["findings"].append(
                    {
                        "dimension": key,
                        "text": f"{label}: posts with {best['value']} got {best['vs_average']}% more "
                        "engagement "
                        f"than your average ({best['posts']} posts).",
                        "posts": best["posts"],
                        "lift": best["vs_average"],
                    }
                )
    result["findings"].sort(key=lambda f: -f["lift"])
    return {
        **result,
        "basis": "your_data",
        "avg_engagement": round(average, 1),
        "note": f"Based on {len(measured)} published posts with recorded results. Groups need at least "
        f"{MIN_GROUP} posts to be compared. Small samples can mislead: treat these as hints.",
    }


# ---------------------------------------------------------------------------
# A/B poster tests
# ---------------------------------------------------------------------------


def _z_test(a: dict[str, Any], b: dict[str, Any]) -> float | None:
    """Two-proportion z statistic for engagement / impressions (None when not computable)."""

    n1, n2 = int(a.get("impressions") or 0), int(b.get("impressions") or 0)
    if n1 <= 0 or n2 <= 0:
        return None
    x1, x2 = min(engagement(a), n1), min(engagement(b), n2)
    pooled = (x1 + x2) / (n1 + n2)
    se = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    if se == 0:
        return None
    return (x1 / n1 - x2 / n2) / se


def experiment_result(
    experiment: dict[str, Any],
    post_a: dict[str, Any] | None,
    post_b: dict[str, Any] | None,
    assets: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    variants = {
        "a": post_row(post_a, assets) if post_a else None,
        "b": post_row(post_b, assets) if post_b else None,
    }
    base = {
        "id": experiment["id"],
        "name": experiment.get("name") or "Poster test",
        "created_at": experiment.get("created_at"),
        "variants": variants,
        "winner": None,
        "confidence": None,
    }
    if not post_a or not post_b:
        return {**base, "verdict": "missing", "note": "One of the posts was deleted."}
    ma, mb = post_a.get("metrics"), post_b.get("metrics")
    if not isinstance(ma, dict) or not isinstance(mb, dict):
        return {
            **base,
            "verdict": "waiting",
            "note": "Publish both posts and record their results (with impressions if you can).",
        }

    z = _z_test(ma, mb)
    if z is not None:
        if abs(z) >= Z_95:
            winner = "a" if z > 0 else "b"
            return {
                **base,
                "verdict": "winner",
                "winner": winner,
                "confidence": "95%",
                "note": f"Variant {winner.upper()} has a higher engagement rate; the difference is "
                "unlikely to be chance (95% confidence, two-proportion test).",
            }
        return {
            **base,
            "verdict": "too_close",
            "note": "The engagement rates are too close to call. "
            "More impressions are needed before picking a winner.",
        }
    ea, eb = engagement(ma), engagement(mb)
    high, low = max(ea, eb), min(ea, eb)
    if high - low >= 5 and high >= 1.5 * max(low, 1):
        winner = "a" if ea > eb else "b"
        return {
            **base,
            "verdict": "leaning",
            "winner": winner,
            "note": f"Variant {winner.upper()} got more engagement, but without impressions this is only "
            "indicative: reach can differ a lot between two posts.",
        }
    return {
        **base,
        "verdict": "too_close",
        "note": "No clear difference. Add impressions for a proper comparison.",
    }

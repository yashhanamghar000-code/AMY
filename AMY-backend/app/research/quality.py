"""
Source quality score (0-100) with the reasons behind it.

Rule-based and explainable, not a judgement of truth: it rewards sources that
are recent, were actually read, use https and come from official domains, and
warns about sources that are biased by nature (a competitor's or our own site)
or whose date is unknown. The UI always shows the reasons next to the score.
"""

from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

OFFICIAL_SUFFIXES = (
    ".gov", ".gov.uk", ".gov.in", ".edu", ".ac.uk", ".ac.in", ".int", ".europa.eu", ".un.org",
)


def _parse_date(value: Any) -> datetime | None:
    if not value:
        return None
    text = str(value).strip()[:40].replace("Z", "+00:00")
    for candidate in (text, text[:10]):
        try:
            parsed = datetime.fromisoformat(candidate)
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def score_source(
    source: dict[str, Any], *, text_chars: int | None = None, now: datetime | None = None
) -> dict:
    now = now or datetime.now(timezone.utc)
    url = str(source.get("url") or "")
    host = (urlparse(url).hostname or "").lower()
    kind = str(source.get("source_type") or "web")
    score = 50
    reasons: list[str] = []

    published = _parse_date(source.get("published_at"))
    if published is None:
        score -= 10
        reasons.append("Publication date unknown")
    else:
        age_days = (now - published).days
        if age_days < 0:
            reasons.append("Date is in the future (check it)")
            score -= 5
        elif age_days <= 90:
            score += 20
            reasons.append("Published in the last 3 months")
        elif age_days <= 365:
            score += 10
            reasons.append("Published in the last year")
        elif age_days <= 730:
            reasons.append("1–2 years old")
        else:
            score -= 15
            reasons.append("More than 2 years old")

    if text_chars is not None:
        if text_chars >= 1500:
            score += 15
            reasons.append("Full page was read")
        elif text_chars >= 300:
            score += 5
            reasons.append("Part of the page was read")
        else:
            score -= 10
            reasons.append("Only a short snippet was available")

    if url.startswith("https://"):
        score += 5
    else:
        score -= 10
        reasons.append("Not served over https")

    if any(host.endswith(suffix) for suffix in OFFICIAL_SUFFIXES):
        score += 15
        reasons.append("Official / academic domain")

    if kind == "competitor_site":
        score -= 15
        reasons.append("Competitor's own site (one-sided)")
    elif kind == "company_site":
        reasons.append("Your own website")
    elif kind == "mock" or host == "example.com":
        score = min(score, 30)
        reasons.append("Demo data (mock mode)")

    score = max(0, min(100, score))
    label = "high" if score >= 70 else "medium" if score >= 45 else "low"
    return {"score": score, "label": label, "reasons": reasons}


def annotate(sources: list[dict[str, Any]], evidence: list[dict[str, Any]] | None = None) -> list[dict]:
    """Copy of ``sources`` with a ``quality`` entry each (text length from the evidence)."""

    lengths = {str(e.get("url") or ""): len(str(e.get("text") or "")) for e in evidence or []}
    out = []
    for source in sources or []:
        item = dict(source)
        url = str(item.get("url") or "")
        item["quality"] = score_source(item, text_chars=lengths.get(url) if lengths else None)
        out.append(item)
    return out

"""
Research intelligence: trend radar (E24) and competitor watch (E23).

Both only report what they really found: trend ideas must point at a search
result that was returned; competitor summaries are written from the headlines
fetched from the watched pages. Mock mode uses clearly labelled example data.
"""

import logging
import re
import time
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from app.core.config import get_settings
from app.research.extractor import domain_of
from app.research.fetcher import FetchError, fetch_html
from app.research.quality import annotate
from app.research.research_engine import get_research_engine
from app.services.writing_service import STR, _json, _obj

logger = logging.getLogger(__name__)

MAX_WATCHES = 10
MAX_LINKS = 30
MAX_TREND_ITEMS = 12


# ---------------------------------------------------------------------------
# E24 trend radar
# ---------------------------------------------------------------------------


def trend_queries(profile: dict[str, Any]) -> list[str]:
    industry = str(profile.get("industry") or "").strip()
    pillars = [str(p).strip() for p in profile.get("content_pillars") or [] if str(p).strip()]
    queries = [f"{industry} news" if industry else ""]
    queries += [f"{p} {industry} news".strip() for p in pillars[:2]]
    return [q for q in dict.fromkeys(queries) if q][:3] or ["industry news"]


async def scan_trends(profile: dict[str, Any]) -> dict[str, Any]:
    engine = get_research_engine()
    queries = trend_queries(profile)
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for query in queries:
        for source in await engine.search(query, limit=6):
            if source.url in seen:
                continue
            seen.add(source.url)
            items.append({
                "title": source.title or source.domain,
                "url": source.url,
                "domain": source.domain or domain_of(source.url),
                "snippet": (source.snippet or "")[:300],
                "published_at": source.published_at,
                "source_type": source.source_type,
                "query": query,
            })
    items = annotate(items)
    # Best score first; newest first among equal scores (stable sorts).
    items.sort(key=lambda i: str(i.get("published_at") or ""), reverse=True)
    items.sort(key=lambda i: -i["quality"]["score"])
    items = items[:MAX_TREND_ITEMS]

    ideas = await _trend_ideas(profile, items)
    return {
        "queries": queries,
        "items": items,
        "ideas": ideas,
        "note": "" if items else "Web search returned no results. Try again later.",
        "created_at": time.time(),
    }


async def _trend_ideas(profile: dict[str, Any], items: list[dict[str, Any]]) -> list[dict[str, str]]:
    if not items:
        return []
    if get_settings().mock_mode:
        return [
            {"idea": f"Our take on: {item['title'][:90]}", "angle": "What it means for our customers",
             "source_url": item["url"], "source_title": item["title"]}
            for item in items[:3]
        ]
    numbered = "\n".join(f"[{n}] {i['title']} — {i['snippet'][:200]}" for n, i in enumerate(items, start=1))
    schema = _obj({"ideas": {"type": "array", "items": _obj({"source": {"type": "integer"}, "idea": STR,
                                                               "angle": STR})}})
    data = await _json(
        profile,
        "From today's news items below, suggest up to 5 LinkedIn post ideas for the company. Each idea "
        "must be based on exactly one numbered item (give its number) and must not add facts that are "
        f"not in that item. Max 20 words per idea, angle max 12 words.\n\nNEWS:\n{numbered}",
        "trend_ideas",
        schema,
    )
    ideas = []
    for raw in data.get("ideas") or []:
        try:
            index = int((raw or {}).get("source")) - 1
        except (TypeError, ValueError):
            continue
        if 0 <= index < len(items) and str(raw.get("idea") or "").strip():
            ideas.append({
                "idea": " ".join(str(raw["idea"]).split())[:200],
                "angle": " ".join(str(raw.get("angle") or "").split())[:120],
                "source_url": items[index]["url"],
                "source_title": items[index]["title"],
            })
    return ideas[:5]


# ---------------------------------------------------------------------------
# E23 competitor watch
# ---------------------------------------------------------------------------


def extract_links(html: str, base_url: str) -> list[dict[str, str]]:
    """Headline links on a blog / news page (same site, readable text)."""

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(("script", "style", "noscript", "nav", "footer", "header", "form")):
        tag.decompose()
    base_host = domain_of(base_url)
    preferred = soup.select("article a[href], h1 a[href], h2 a[href], h3 a[href]")
    anchors = preferred if len(preferred) >= 3 else soup.find_all("a", href=True)
    links: list[dict[str, str]] = []
    seen: set[str] = set()
    for anchor in anchors:
        href = str(anchor.get("href") or "").strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        url = urljoin(base_url, href).split("#")[0]
        host = domain_of(url)
        same_site = host == base_host or host.endswith("." + base_host)
        if urlparse(url).scheme not in ("http", "https") or not same_site:
            continue
        text = " ".join(anchor.get_text(" ", strip=True).split())
        if not 20 <= len(text) <= 160 or url in seen or url.rstrip("/") == base_url.rstrip("/"):
            continue
        seen.add(url)
        links.append({"title": text, "url": url})
        if len(links) >= MAX_LINKS:
            break
    return links


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "site"


def _mock_snapshot(watch: dict[str, Any]) -> list[dict[str, str]]:
    """Example headlines; each check adds one new 'post' so changes can be shown."""

    checks = int(watch.get("checks") or 0)
    name = watch.get("name") or "Competitor"
    return [
        {"title": f"{name} example post {n}: product update (demo data)",
         "url": f"https://example.com/{_slug(name)}/post-{n}"}
        for n in range(checks + 3, checks, -1)
    ]


async def check_watch(watch: dict[str, Any]) -> dict[str, Any]:
    previous = {item["url"] for item in watch.get("snapshot") or []}
    first = not watch.get("last_checked_at")
    error = ""
    if get_settings().mock_mode:
        links = _mock_snapshot(watch)
    else:
        try:
            final_url, html = await fetch_html(watch["url"], timeout=get_settings().research_timeout_seconds)
            links = extract_links(html, final_url)
        except FetchError as exc:
            links, error = [], f"Could not read the page ({exc})."
    new_items = [] if first else [item for item in links if item["url"] not in previous]
    return {
        "watch_id": watch["id"],
        "name": watch.get("name", ""),
        "url": watch.get("url", ""),
        "first_check": first,
        "new_items": new_items,
        "recent_items": links[:5],
        "snapshot": links or (watch.get("snapshot") or []),
        "error": error,
    }


async def summarize_report(profile: dict[str, Any], results: list[dict[str, Any]]) -> str:
    new = [(r["name"], item["title"]) for r in results for item in r["new_items"]]
    if not new:
        if all(r["first_check"] for r in results if not r["error"]):
            return "First check: AMY saved what each page shows now and will report new posts next time."
        return "No new posts found since the last check."
    if get_settings().mock_mode:
        names = sorted({name for name, _ in new})
        return f"{len(new)} new post(s) found ({', '.join(names)}). Example data in demo mode."
    lines = "\n".join(f"- {name}: {title}" for name, title in new[:40])
    data = await _json(
        profile,
        "Summarise in at most 4 sentences what these competitors published, using ONLY the headlines "
        "below. Do not guess content that is not in a headline. Then add one sentence on a possible "
        f"response for our company.\n\nNEW HEADLINES:\n{lines}",
        "competitor_watch_summary",
        _obj({"summary": STR}),
    )
    return " ".join(str(data.get("summary") or "").split())[:1200] or "New posts were found (see the list)."

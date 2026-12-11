"""
Web search backends (no API key needed).

* duckduckgo - DuckDuckGo's HTML results page. Fine for light, personal use;
  it can rate-limit or change its markup.
* searxng    - your own SearXNG instance (JSON API). Recommended for
  production / heavier use: ``SEARCH_PROVIDER=searxng`` + ``SEARXNG_URL``.
* mock       - offline results for tests.
"""

import logging
from abc import ABC, abstractmethod
from urllib.parse import parse_qs, unquote, urlparse

import httpx
from bs4 import BeautifulSoup

from app.research.extractor import domain_of
from app.research.fetcher import USER_AGENT
from app.research.models import Source

logger = logging.getLogger(__name__)


class SearchError(Exception):
    pass


class WebSearch(ABC):
    name = "abstract"

    @abstractmethod
    async def search(self, query: str, *, limit: int = 6) -> list[Source]:
        raise NotImplementedError


class DuckDuckGoSearch(WebSearch):
    name = "duckduckgo"
    URL = "https://html.duckduckgo.com/html/"

    def __init__(self, *, timeout: float = 15.0, transport: httpx.AsyncBaseTransport | None = None):
        self.timeout = timeout
        self.transport = transport

    async def search(self, query: str, *, limit: int = 6) -> list[Source]:
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout,
                headers={"User-Agent": USER_AGENT},
                transport=self.transport,
            ) as client:
                response = await client.post(self.URL, data={"q": query})
        except httpx.HTTPError as exc:
            raise SearchError("Web search is not reachable.") from exc
        if response.status_code != 200:
            raise SearchError(f"Web search returned HTTP {response.status_code}.")
        return parse_duckduckgo(response.text, limit=limit)


def _real_url(href: str) -> str:
    if href.startswith("//"):
        href = "https:" + href
    parsed = urlparse(href)
    if parsed.netloc.endswith("duckduckgo.com") and parsed.path.startswith("/l/"):
        target = parse_qs(parsed.query).get("uddg", [""])[0]
        return unquote(target)
    return href


def parse_duckduckgo(html: str, *, limit: int) -> list[Source]:
    soup = BeautifulSoup(html, "html.parser")
    results: list[Source] = []
    seen: set[str] = set()
    for item in soup.select("div.result"):
        if "result--ad" in (item.get("class") or []):
            continue
        link = item.select_one("a.result__a")
        if not link or not link.get("href"):
            continue
        url = _real_url(str(link["href"]))
        if not url.startswith(("http://", "https://")) or url in seen:
            continue
        seen.add(url)
        snippet = item.select_one(".result__snippet")
        results.append(
            Source(
                url=url,
                title=link.get_text(" ", strip=True),
                domain=domain_of(url),
                snippet=snippet.get_text(" ", strip=True) if snippet else "",
            )
        )
        if len(results) >= limit:
            break
    return results


class SearxngSearch(WebSearch):
    name = "searxng"

    def __init__(self, base_url: str, *, timeout: float = 15.0, transport=None):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.transport = transport

    async def search(self, query: str, *, limit: int = 6) -> list[Source]:
        try:
            async with httpx.AsyncClient(timeout=self.timeout, transport=self.transport) as client:
                response = await client.get(
                    f"{self.base_url}/search", params={"q": query, "format": "json"}
                )
        except httpx.HTTPError as exc:
            raise SearchError("The search service is not reachable.") from exc
        if response.status_code != 200:
            raise SearchError(f"The search service returned HTTP {response.status_code}.")
        results: list[Source] = []
        for item in (response.json().get("results") or [])[:limit]:
            url = str(item.get("url") or "")
            if not url.startswith(("http://", "https://")):
                continue
            results.append(
                Source(
                    url=url,
                    title=str(item.get("title") or ""),
                    domain=domain_of(url),
                    snippet=str(item.get("content") or ""),
                    published_at=item.get("publishedDate"),
                )
            )
        return results


class MockWebSearch(WebSearch):
    name = "mock"

    async def search(self, query: str, *, limit: int = 6) -> list[Source]:
        return [
            Source(
                url=f"https://example.com/research/{i}",
                title=f"Example source {i} about {query[:60]}",
                domain="example.com",
                snippet="Offline example result used in demo mode and tests.",
                source_type="mock",
            )
            for i in range(1, min(limit, 3) + 1)
        ]

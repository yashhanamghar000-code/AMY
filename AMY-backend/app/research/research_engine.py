"""ResearchEngine: search -> fetch -> extract -> ResearchBundle."""

import asyncio
import logging
from collections.abc import Awaitable, Callable

from app.core.config import Settings, get_settings
from app.research.extractor import domain_of, extract
from app.research.fetcher import FetchError, fetch_html, fetch_rendered
from app.research.models import ResearchBundle, Source
from app.research.search import (
    DuckDuckGoSearch,
    MockWebSearch,
    SearchError,
    SearxngSearch,
    WebSearch,
)

logger = logging.getLogger(__name__)

Fetcher = Callable[[str], Awaitable[tuple[str, str]]]


def build_search(settings: Settings) -> WebSearch:
    if settings.mock_mode or settings.search_provider == "mock":
        return MockWebSearch()
    if settings.search_provider == "searxng":
        if not settings.searxng_url:
            logger.warning("SEARCH_PROVIDER=searxng without SEARXNG_URL; using DuckDuckGo.")
        else:
            return SearxngSearch(settings.searxng_url, timeout=settings.research_timeout_seconds)
    return DuckDuckGoSearch(timeout=settings.research_timeout_seconds)


class ResearchEngine:
    def __init__(
        self,
        settings: Settings | None = None,
        *,
        search: WebSearch | None = None,
        fetcher: Fetcher | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.search_backend = search or build_search(self.settings)
        self.offline = isinstance(self.search_backend, MockWebSearch)
        self._fetcher = fetcher

    async def _fetch(self, url: str) -> tuple[str, str]:
        if self._fetcher:
            return await self._fetcher(url)
        timeout = self.settings.research_timeout_seconds
        try:
            return await fetch_html(url, timeout=timeout)
        except FetchError:
            if self.settings.research_use_playwright:
                return await fetch_rendered(url, timeout=timeout + 10)
            raise

    async def enrich(self, source: Source) -> Source:
        """Download and extract one source in place (errors are swallowed)."""

        if self.offline:
            source.content = source.snippet
            return source
        try:
            final_url, html = await self._fetch(source.url)
        except Exception as exc:  # network trouble must not fail research
            logger.info("Research fetch skipped for %s (%s).", domain_of(source.url), type(exc).__name__)
            return source
        page = extract(html, final_url, max_chars=self.settings.research_page_chars)
        source.title = source.title or page.title
        source.snippet = source.snippet or page.description
        source.content = page.text
        source.published_at = source.published_at or page.published_at
        source.fetched = bool(page.text)
        return source

    async def search(self, query: str, *, limit: int | None = None) -> list[Source]:
        limit = limit or self.settings.research_max_results
        try:
            return await self.search_backend.search(query, limit=limit)
        except SearchError as exc:
            logger.warning("Web search failed: %s", exc)
            return []

    async def site(self, url: str, *, source_type: str = "company_site") -> Source | None:
        source = Source(url=url, domain=domain_of(url), source_type=source_type)
        await self.enrich(source)
        return source if (source.fetched or self.offline) else None

    async def research(
        self,
        topic: str,
        *,
        context: str = "",
        sites: list[tuple[str, str]] | None = None,
    ) -> ResearchBundle:
        """``sites`` = [(url, source_type), ...] fetched in addition to search."""

        bundle = ResearchBundle(topic=topic)
        queries = [topic]
        if context and context.lower() not in topic.lower():
            queries.append(f"{topic} {context}")
        bundle.queries = queries[:2]

        seen: set[str] = set()
        for query in bundle.queries:
            for source in await self.search(query):
                if source.url not in seen:
                    seen.add(source.url)
                    bundle.sources.append(source)
        bundle.sources = bundle.sources[: self.settings.research_max_results]
        if not bundle.sources:
            bundle.notes.append("Web search returned no results.")

        # Fetch the top pages in parallel (bounded).
        top = bundle.sources[: self.settings.research_fetch_pages]
        semaphore = asyncio.Semaphore(3)

        async def run(source: Source) -> None:
            async with semaphore:
                await self.enrich(source)

        await asyncio.gather(*(run(source) for source in top))

        for url, source_type in sites or []:
            if not url or url in seen:
                continue
            site = await self.site(url, source_type=source_type)
            if site:
                seen.add(site.url)
                bundle.sources.insert(0, site)
            else:
                bundle.notes.append(f"Could not read {domain_of(url) or 'the website'}.")
        return bundle


def get_research_engine() -> ResearchEngine:
    return ResearchEngine(get_settings())


def filter_cited_sources(model_sources: list[dict], bundle: ResearchBundle) -> list[dict]:
    """Keep only sources the engine really found; fill details from the bundle.

    Local models sometimes invent URLs. Anything not in the bundle is dropped;
    if nothing valid remains, the bundle's own sources are listed instead.
    """

    by_url = {source.url.rstrip("/"): source for source in bundle.sources}
    kept: list[dict] = []
    for item in model_sources or []:
        url = str((item or {}).get("url") or "").rstrip("/")
        source = by_url.get(url)
        if source is None:
            continue
        kept.append(
            {
                "title": source.title or str(item.get("title") or source.domain),
                "url": source.url,
                "domain": source.domain,
                "published_at": source.published_at,
                "source_type": source.source_type,
                "summary": str(item.get("summary") or source.snippet)[:500],
            }
        )
    if kept:
        return kept
    return [
        {
            "title": source.title or source.domain,
            "url": source.url,
            "domain": source.domain,
            "published_at": source.published_at,
            "source_type": source.source_type,
            "summary": source.snippet[:500],
        }
        for source in bundle.sources
    ]

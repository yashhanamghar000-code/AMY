"""SearchProvider backed by the research engine (real web search, no AI vendor)."""

from app.integrations.search.client import SearchProvider
from app.research.research_engine import ResearchEngine
from app.research.safety import UnsafeURLError, normalize_url


class EngineSearchProvider(SearchProvider):
    def __init__(self, engine: ResearchEngine) -> None:
        self.engine = engine

    async def search(self, query: str) -> list[dict]:
        bundle = await self.engine.research(query)
        return [
            {**source.public(), "content": source.content, "query": query}
            for source in bundle.sources
        ]

    async def fetch(self, url: str) -> dict:
        try:
            source = await self.engine.site(normalize_url(url), source_type="web")
        except UnsafeURLError:
            source = None
        if source is None:
            return {"url": url, "content": "", "source_type": "unavailable"}
        return {**source.public(), "content": source.content}

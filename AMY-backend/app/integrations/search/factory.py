from app.core.config import get_settings
from app.integrations.search.client import SearchProvider
from app.integrations.search.mock_search import MockSearchProvider


def get_search_provider() -> SearchProvider:
    """
    MOCK_MODE=true:  MockSearchProvider (offline)
    otherwise:       EngineSearchProvider (real web search + page extraction)
    """

    settings = get_settings()

    if settings.mock_mode:
        return MockSearchProvider()

    from app.integrations.search.engine_search import EngineSearchProvider
    from app.research.research_engine import get_research_engine

    return EngineSearchProvider(get_research_engine())

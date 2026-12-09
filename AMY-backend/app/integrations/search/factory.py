from app.ai.manager import get_ai_manager
from app.core.config import get_settings
from app.integrations.search.client import SearchProvider
from app.integrations.search.mock_search import MockSearchProvider


def get_search_provider() -> SearchProvider:
    """
    Return the appropriate search provider.

    MOCK_MODE=true:
        MockSearchProvider

    MOCK_MODE=false:
        AIWebSearchProvider (uses the configured AI provider)
    """

    settings = get_settings()

    if settings.mock_mode:
        return MockSearchProvider()

    from app.integrations.search.ai_search import AIWebSearchProvider

    return AIWebSearchProvider(
        ai=get_ai_manager()
    )

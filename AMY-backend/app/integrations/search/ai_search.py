from app.ai.manager import AIManager
from app.integrations.search.client import SearchProvider


class AIWebSearchProvider(SearchProvider):
    """Web search through the configured AI provider's search tool."""

    def __init__(
        self,
        ai: AIManager,
    ) -> None:
        self.ai = ai

    async def search(
        self,
        query: str,
    ) -> list[dict]:

        result = await self.ai.generate_text(
            instructions=(
                "Search the web for the user's query. "
                "Return a concise research-oriented summary "
                "with the important sources used."
            ),
            input_text=query,
            use_web_search=True,
        )

        return [
            {
                "summary": result.text,
                "response_id": result.response_id,
            }
        ]

    async def fetch(
        self,
        url: str,
    ) -> dict:

        result = await self.ai.generate_text(
            instructions=(
                "Analyze the supplied URL and summarize "
                "the useful information available from it."
            ),
            input_text=url,
            use_web_search=True,
        )

        return {
            "url": url,
            "content": result.text,
            "response_id": result.response_id,
        }

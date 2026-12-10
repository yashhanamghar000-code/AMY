import logging
import time
from typing import Any

from app.agents.base_agent import BaseAgent
from app.agents.brand import brand_block, load_profile, render
from app.agents.keyword_agent.prompts import SYSTEM_PROMPT
from app.agents.keyword_agent.schemas import (
    Hashtag,
    Keyword,
    KeywordResearchResult,
)
from app.ai.manager import get_ai_manager
from app.core.config import get_settings
from app.integrations.search.factory import (
    get_search_provider,
)
from app.repositories import get_store

logger = logging.getLogger(__name__)


KEYWORD_SCHEMA = {
    "type": "object",
    "properties": {
        "topic": {
            "type": "string",
        },
        "primary_keywords": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                    },
                    "keyword_type": {
                        "type": "string",
                    },
                    "relevance_score": {
                        "type": "number",
                    },
                    "reason": {
                        "type": "string",
                    },
                },
                "required": [
                    "keyword",
                    "keyword_type",
                    "relevance_score",
                    "reason",
                ],
                "additionalProperties": False,
            },
        },
        "secondary_keywords": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                    },
                    "keyword_type": {
                        "type": "string",
                    },
                    "relevance_score": {
                        "type": "number",
                    },
                    "reason": {
                        "type": "string",
                    },
                },
                "required": [
                    "keyword",
                    "keyword_type",
                    "relevance_score",
                    "reason",
                ],
                "additionalProperties": False,
            },
        },
        "long_tail_keywords": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                    },
                    "keyword_type": {
                        "type": "string",
                    },
                    "relevance_score": {
                        "type": "number",
                    },
                    "reason": {
                        "type": "string",
                    },
                },
                "required": [
                    "keyword",
                    "keyword_type",
                    "relevance_score",
                    "reason",
                ],
                "additionalProperties": False,
            },
        },
        "hashtags": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "hashtag": {
                        "type": "string",
                    },
                    "relevance_score": {
                        "type": "number",
                    },
                    "reason": {
                        "type": "string",
                    },
                },
                "required": [
                    "hashtag",
                    "relevance_score",
                    "reason",
                ],
                "additionalProperties": False,
            },
        },
    },
    "required": [
        "topic",
        "primary_keywords",
        "secondary_keywords",
        "long_tail_keywords",
        "hashtags",
    ],
    "additionalProperties": False,
}


class KeywordAgent(BaseAgent):

    name = "keyword"
    display_name = "Keyword Agent"
    version = "2.0.0"

    capabilities = [
        "WEB_SEARCH",
        "KEYWORD_RESEARCH",
        "HASHTAG_RESEARCH",
    ]

    async def run(
        self,
        task_id: str,
        input_data: dict[str, Any],
    ) -> dict[str, Any]:

        self.status = "RUNNING"

        topic = str(
            input_data.get(
                "topic",
                "",
            )
        ).strip()

        if not topic:
            self.status = "FAILED"

            raise ValueError(
                "Keyword research topic is required."
            )

        start = time.perf_counter()

        try:

            search_provider = get_search_provider()

            search_context = (
                await search_provider.search(
                    f"keywords hashtags {topic}"
                )
            )

            settings = get_settings()

            profile = await load_profile()
            pillars = list(profile.get("content_pillars") or [])
            own_hashtags = list(profile.get("preferred_hashtags") or [])

            if settings.mock_mode:

                primary = [topic] + pillars[:1]
                secondary = pillars[1:3] or [f"{topic} best practices"]
                tags = own_hashtags[:3] or [
                    "#" + "".join(word.capitalize() for word in topic.split()[:3] if word.isalnum())
                ]

                result = KeywordResearchResult(
                    topic=topic,
                    primary_keywords=[
                        Keyword(
                            keyword=keyword,
                            keyword_type="primary",
                            relevance_score=1.0 - index * 0.05,
                            reason="Direct match to the topic and the company's focus.",
                        )
                        for index, keyword in enumerate(primary)
                    ],
                    secondary_keywords=[
                        Keyword(
                            keyword=keyword,
                            keyword_type="secondary",
                            relevance_score=0.85,
                            reason="Related content pillar of the company.",
                        )
                        for keyword in secondary
                    ],
                    long_tail_keywords=[
                        Keyword(
                            keyword=f"how to get started with {topic}",
                            keyword_type="long_tail",
                            relevance_score=0.8,
                            reason="Specific, practical search intent.",
                        ),
                    ],
                    hashtags=[
                        Hashtag(
                            hashtag=tag if tag.startswith("#") else f"#{tag}",
                            relevance_score=0.9,
                            reason="Relevant to the topic and the brand.",
                        )
                        for tag in tags
                        if tag.strip("#")
                    ],
                )

            else:

                ai = get_ai_manager()

                prompt = f"""
Research useful keywords and hashtags for:

{topic}

{brand_block(profile)}

Additional research material:

{search_context}
"""

                response = await ai.generate_json(
                    instructions=render(SYSTEM_PROMPT, profile),
                    input_text=prompt,
                    schema_name="keyword_research_result",
                    schema=KEYWORD_SCHEMA,
                    use_web_search=True,
                )

                result = (
                    KeywordResearchResult.model_validate(
                        response["data"]
                    )
                )

            duration_ms = int(
                (time.perf_counter() - start) * 1000
            )

            await get_store().add_keyword(
                {
                    "task_id": task_id,
                    "topic": topic,
                    "result": result.model_dump(),
                    "duration_ms": duration_ms,
                }
            )

            self.status = "COMPLETED"

            return {
                "agent": self.name,
                "task_id": task_id,
                "status": "COMPLETED",
                "duration_ms": duration_ms,
                "result": result.model_dump(),
            }

        except Exception:

            self.status = "FAILED"

            logger.exception(
                "Keyword agent failed."
            )

            raise
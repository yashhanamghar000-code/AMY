import logging
import time
from typing import Any

from app.agents.base_agent import BaseAgent
from app.agents.brand import brand_block, company_name, load_profile, render
from app.agents.research_agent.prompts import SYSTEM_PROMPT
from app.agents.research_agent.schemas import (
    ResearchResult,
)
from app.ai.manager import get_ai_manager
from app.core.config import get_settings
from app.integrations.search.factory import (
    get_search_provider,
)
from app.repositories import get_store
from app.research.quality import annotate as annotate_quality
from app.research.research_engine import filter_cited_sources, get_research_engine

logger = logging.getLogger(__name__)


# =============================================================
# JSON schema used for structured AI output (provider-neutral)
# =============================================================

RESEARCH_SCHEMA = {
    "type": "object",
    "properties": {
        "topic": {
            "type": "string",
        },
        "summary": {
            "type": "string",
        },
        "trends": {
            "type": "array",
            "items": {
                "type": "string",
            },
        },
        "important_findings": {
            "type": "array",
            "items": {
                "type": "string",
            },
        },
        "content_opportunities": {
            "type": "array",
            "items": {
                "type": "string",
            },
        },
        "recommendations": {
            "type": "array",
            "items": {
                "type": "string",
            },
        },
        "sources": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {
                        "type": "string",
                    },
                    "url": {
                        "type": "string",
                    },
                    "domain": {
                        "type": "string",
                    },
                    "published_at": {
                        "type": [
                            "string",
                            "null",
                        ],
                    },
                    "source_type": {
                        "type": "string",
                    },
                    "summary": {
                        "type": "string",
                    },
                },
                "required": [
                    "title",
                    "url",
                    "domain",
                    "published_at",
                    "source_type",
                    "summary",
                ],
                "additionalProperties": False,
            },
        },
    },
    "required": [
        "topic",
        "summary",
        "trends",
        "important_findings",
        "content_opportunities",
        "recommendations",
        "sources",
    ],
    "additionalProperties": False,
}


MOCK_EVIDENCE = (
    "Example data for demo mode (not real figures). In the example survey, 62% of {topic} "
    "teams reviewed results weekly, 41% monthly and 17% quarterly. Teams that reviewed weekly "
    "reported 3x faster reactions to change."
)


def _evidence(bundle, topic: str) -> list[dict[str, str]]:
    if bundle is None:  # mock mode: clearly labelled example text
        return [{
            "url": "https://example.com/research/1",
            "title": "Example source (demo data)",
            "domain": "example.com",
            "text": MOCK_EVIDENCE.format(topic=topic[:60]),
        }]
    items = []
    for source in bundle.sources:
        text = (source.content or source.snippet or "").strip()
        if text:
            items.append({
                "url": source.url,
                "title": source.title,
                "domain": source.domain,
                "text": text[:4000],
            })
    return items[:8]


class ResearchAgent(BaseAgent):
    """
    AMY Research Agent.

    Responsibilities:

    - research topics
    - analyze recent information
    - identify trends
    - identify important findings
    - identify content opportunities
    - provide recommendations
    - retain source information
    """

    name = "research"

    display_name = "Research Agent"

    version = "2.0.0"

    capabilities = [
        "WEB_SEARCH",
        "WEB_FETCH",
        "RESEARCH",
    ]

    async def run(
        self,
        task_id: str,
        input_data: dict[str, Any],
    ) -> dict[str, Any]:

        self.status = "RUNNING"

        # -----------------------------------------------------
        # Extract topic
        # -----------------------------------------------------

        topic = str(
            input_data.get(
                "topic",
                "",
            )
        ).strip()

        if not topic:

            self.status = "FAILED"

            raise ValueError(
                "Research topic is required."
            )

        start_time = time.perf_counter()

        settings = get_settings()

        try:

            # -------------------------------------------------
            # Get configured search provider
            # -------------------------------------------------

            profile = await load_profile()
            company = company_name(profile)

            bundle = None

            if settings.mock_mode:
                search_results = await get_search_provider().search(topic)
                source_context = "\n\n".join(
                    str(result)
                    for result in search_results
                )
            else:
                # Real web research (independent of the AI model).
                bundle = await get_research_engine().research(
                    topic,
                    context=str(profile.get("industry") or ""),
                    sites=_sites(input_data, profile),
                )
                search_results = [source.public() for source in bundle.sources]
                source_context = bundle.as_context()

            research_prompt = f"""
Research the following topic for {company}:

TOPIC:
{topic}

{brand_block(profile)}

AVAILABLE RESEARCH MATERIAL:
{source_context}

Your goal is to produce a high-quality research report.

Focus on:

1. Current developments
2. Important trends
3. Important findings
4. Business implications
5. LinkedIn content opportunities
6. Recommended angles for {company}
7. Reliable sources

Clearly distinguish facts from interpretation.
Only cite sources from AVAILABLE RESEARCH MATERIAL, using their exact URL.
If the material is thin, say so in the summary instead of guessing.

Do not fabricate:
- statistics
- URLs
- publication dates
- organizations
- engagement numbers
"""

            # =================================================
            # MOCK MODE
            # =================================================

            if settings.mock_mode:

                result = ResearchResult(
                    topic=topic,

                    summary=(
                        f"Mock research completed for "
                        f"{topic}."
                    ),

                    trends=[
                        f"Interest in {topic} is growing among {company}'s audience.",
                        "Buyers increasingly expect practical, proven examples.",
                    ],

                    important_findings=[
                        "Decision makers want clear business outcomes, not jargon.",
                        "Educational content earns more trust than promotional posts.",
                    ],

                    content_opportunities=[
                        f"Explain practical use cases of {topic}.",
                        "Compare the old way and the new way with a simple example.",
                        f"Share how {company} helps customers get started.",
                    ],

                    recommendations=[
                        (
                            "Use an educational "
                            "thought-leadership approach."
                        ),
                        "Focus on practical examples instead of generic hype.",
                    ],

                    sources=[
                        {
                            "title": item.get(
                                "title",
                                "Mock Source",
                            ),
                            "url": item.get(
                                "url",
                                "https://example.com",
                            ),
                            "domain": item.get(
                                "domain",
                                "example.com",
                            ),
                            "published_at": item.get(
                                "published_at"
                            ),
                            "source_type": "mock",
                            "summary": item.get(
                                "snippet",
                                "",
                            ),
                        }
                        for item in search_results
                    ],
                )

            # =================================================
            # REAL AI MODE
            # =================================================

            else:

                ai = get_ai_manager()

                response = await ai.generate_json(
                    instructions=render(SYSTEM_PROMPT, profile),
                    input_text=research_prompt,
                    schema_name="research_result",
                    schema=RESEARCH_SCHEMA,
                    use_web_search=True,
                )

                data = dict(response["data"])
                # Never keep a source the engine did not actually find.
                data["sources"] = filter_cited_sources(data.get("sources") or [], bundle)
                result = ResearchResult.model_validate(data)

            # -------------------------------------------------
            # Calculate duration
            # -------------------------------------------------

            duration_ms = int(
                (
                    time.perf_counter()
                    - start_time
                )
                * 1000
            )

            # -------------------------------------------------
            # Save research into temporary memory store
            # -------------------------------------------------

            research_id = str(
                time.time_ns()
            )

            evidence = _evidence(bundle, topic)
            result_data = result.model_dump()
            result_data["sources"] = annotate_quality(result_data.get("sources") or [], evidence)

            stored_research = {
                "id": research_id,
                "task_id": task_id,
                "topic": topic,
                "result": result_data,
                # Verbatim text of the pages that were read: numbers for
                # charts are only ever taken from here (never from the model).
                "evidence": evidence,
                "created_at": time.time(),
                "duration_ms": duration_ms,
            }

            await get_store().add_research(
                stored_research
            )

            # -------------------------------------------------
            # Mark agent complete
            # -------------------------------------------------

            self.status = "COMPLETED"

            return {
                "agent": self.name,

                "task_id": task_id,

                "status": "COMPLETED",

                "duration_ms": duration_ms,

                "research_id": research_id,

                "result": result_data,
            }

        except Exception:

            self.status = "FAILED"

            logger.exception(
                "Research agent failed for task %s",
                task_id,
            )

            raise

        finally:

            # -------------------------------------------------
            # Make sure a finished agent does not stay active
            # -------------------------------------------------

            if self.status not in {
                "RUNNING",
                "STOPPING",
            }:
                logger.info(
                    "Research agent finished for task %s",
                    task_id,
                )

def _sites(input_data: dict[str, Any], profile: dict[str, Any]) -> list[tuple[str, str]]:
    """Pages to read besides search: explicit URLs, and the company site on request."""

    sites: list[tuple[str, str]] = []
    for url in input_data.get("urls") or []:
        if isinstance(url, str) and url.strip():
            sites.append((url.strip(), "web"))
    if input_data.get("include_company_site") and profile.get("website"):
        sites.append((str(profile["website"]), "company_site"))
    return sites[:5]

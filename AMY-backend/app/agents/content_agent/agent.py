import logging
import time
from typing import Any
from uuid import uuid4

from app.agents.base_agent import BaseAgent
from app.agents.brand import brand_block, company_name, load_profile, render
from app.agents.content_agent.prompts import SYSTEM_PROMPT
from app.agents.content_agent.schemas import ContentResult
from app.ai.manager import get_ai_manager
from app.core.config import get_settings
from app.core.tenancy import current_brand_id
from app.repositories import get_store
from app.services.memory_service import memory_service
from app.services.writing_service import TONES

logger = logging.getLogger(__name__)


CONTENT_SCHEMA = {
    "type": "object",
    "properties": {
        "content_type": {
            "type": "string",
        },
        "title": {
            "type": "string",
        },
        "hook": {
            "type": "string",
        },
        "body": {
            "type": "string",
        },
        "cta": {
            "type": "string",
        },
        "keywords": {
            "type": "array",
            "items": {
                "type": "string",
            },
        },
        "hashtags": {
            "type": "array",
            "items": {
                "type": "string",
            },
        },
        "visual_concept": {
            "type": "string",
        },
        "sources_used": {
            "type": "array",
            "items": {
                "type": "string",
            },
        },
    },
    "required": [
        "content_type",
        "title",
        "hook",
        "body",
        "cta",
        "keywords",
        "hashtags",
        "visual_concept",
        "sources_used",
    ],
    "additionalProperties": False,
}


class ContentAgent(BaseAgent):

    name = "content"

    display_name = "Content Agent"

    version = "4.0.0"

    capabilities = [
        "CONTENT_GENERATION",
        "MEMORY_READ",
        "MEMORY_WRITE",
    ]

    async def run(
        self,
        task_id: str,
        input_data: dict[str, Any],
    ) -> dict[str, Any]:

        self.status = "RUNNING"

        start = time.perf_counter()

        topic = str(input_data.get("topic", "")).strip()

        if not topic:
            self.status = "FAILED"
            raise ValueError("A content topic is required.")

        store = get_store()

        try:

            settings = get_settings()

            profile = await load_profile()
            company = company_name(profile)

            memories = await memory_service.search(topic, limit=5)
            memory_context = "\n\n".join(item["content"] for item in memories)

            latest_research = None
            if input_data.get("research_id"):
                # Chained run (campaign): use exactly this research.
                latest_research = await store.get_research(str(input_data["research_id"]))
            if latest_research is None and input_data.get("use_research", True):
                # (Planned posts set use_research=False: unrelated research must not be cited.)
                research_reports = await store.list_research(limit=1)
                latest_research = research_reports[-1] if research_reports else None

            research_context = ""
            sources: list[str] = []

            if latest_research:
                research_data = latest_research.get("result", {}) or {}
                research_context = str(research_data)
                for source in research_data.get("sources", []):
                    url = source.get("url")
                    if url:
                        sources.append(url)

            # =================================================
            # MOCK MODE - deterministic sample built from the profile
            # =================================================

            if settings.mock_mode:

                audience = ", ".join(profile.get("target_audience") or []) or "business leaders"
                hashtags = list(profile.get("preferred_hashtags") or [])[:4] or [
                    "#Business",
                    "#Innovation",
                    "#Leadership",
                ]

                result = ContentResult(
                    content_type="linkedin_post",
                    title=f"{company}: {topic[:80]}",
                    hook=(
                        f"Most {audience.split(',')[0].strip().lower()} don't need more noise. "
                        "They need ideas they can act on this week."
                    ),
                    body=(
                        f"Here is how we at {company} think about it.\n\n"
                        "1. Start from the problem your customer feels, not the technology.\n\n"
                        "2. Make one small change you can measure.\n\n"
                        "3. Share what you learn - including what did not work.\n\n"
                        "Progress comes from consistent, practical steps."
                    ),
                    cta=profile.get("preferred_cta")
                    or "What is the one step your team will take this month?",
                    keywords=(profile.get("content_pillars") or [topic])[:3],
                    hashtags=hashtags,
                    visual_concept=(
                        profile.get("visual_style")
                        or "A clean, professional visual that illustrates the post's main idea."
                    ),
                    sources_used=sources,
                )

            # =================================================
            # REAL AI MODE
            # =================================================

            else:

                ai = get_ai_manager()

                tone = TONES.get(str(input_data.get("tone") or "").lower())
                tone_line = f"\nTONE: {tone}\n" if tone else ""

                prompt = f"""
Create one original LinkedIn post.

TOPIC:
{topic}
{tone_line}
{brand_block(profile)}

RELEVANT MEMORY:
{memory_context or "-"}

LATEST RESEARCH:
{research_context or "-"}

Requirements:

- Strong opening hook
- Practical value for the target audience
- {company}'s perspective and brand voice
- Natural language
- Useful CTA
- Relevant keywords
- Maximum five hashtags
- Visual concept
- Do not invent statistics
- Do not copy source wording
- Use research sources only as supporting context

Keep the post suitable for LinkedIn.
"""

                response = await ai.generate_json(
                    instructions=render(SYSTEM_PROMPT, profile),
                    input_text=prompt,
                    schema_name="content_result",
                    schema=CONTENT_SCHEMA,
                    use_web_search=False,
                )

                result = ContentResult.model_validate(response["data"])

            post_id = str(uuid4())

            duration_ms = int((time.perf_counter() - start) * 1000)

            await store.add_post(
                {
                    "id": post_id,
                    "task_id": task_id,
                    "topic": topic,
                    "research_id": (latest_research or {}).get("id"),
                    "tone": str(input_data.get("tone") or "").lower() or None,
                    "brand_id": current_brand_id(),
                    "status": "DRAFT",
                    **result.model_dump(),
                    "created_at": time.time(),
                    "duration_ms": duration_ms,
                }
            )

            await memory_service.save(
                content=f"Generated LinkedIn post about {topic}. Hook: {result.hook}",
                memory_type="past_post",
                metadata={"post_id": post_id, "topic": topic},
            )

            self.status = "COMPLETED"

            return {
                "agent": self.name,
                "task_id": task_id,
                "status": "COMPLETED",
                "post_id": post_id,
                "duration_ms": duration_ms,
                "result": result.model_dump(),
            }

        except Exception:

            self.status = "FAILED"

            logger.exception("Content agent failed for task %s", task_id)

            raise

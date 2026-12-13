"""
Short-form copy produced by the content model for creatives.

* ``poster_copy``: headline, subtitle, CTA and an image brief (what the
  picture should show, without any text) for one post.

Mock mode derives the copy from the post itself, deterministically.
"""

import re
from typing import Any

from app.agents.brand import brand_block, company_name, render
from app.ai.manager import get_ai_manager
from app.core.config import get_settings
from app.services.image_prompt_builder import concrete_scene, ensure_subject, topic_subject

POSTER_COPY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "headline": {"type": "string"},
        "subtitle": {"type": "string"},
        "cta": {"type": "string"},
        "image_brief": {"type": "string"},
    },
    "required": ["headline", "subtitle", "cta", "image_brief"],
    "additionalProperties": False,
}

POSTER_COPY_SYSTEM = """You are the art director of {company} ({industry}).
You write the words for a LinkedIn poster and brief the illustrator.
Rules:
- The poster is about the post's TOPIC. The picture must show the TOPIC itself,
  not the company's industry, office or products in general.
- headline: max 10 words. If the topic announces something ("coming soon",
  a launch, an event), keep that announcement in the headline
  (e.g. "<the thing>: coming soon"). No hashtags, no emojis.
- subtitle: max 18 words, supports the headline
- cta: 2-4 words (e.g. "Stay tuned", "Learn more")
- image_brief: ONE concrete scene a photographer could shoot, in one
  sentence of 15-35 words, in this order: main subject (from the TOPIC),
  what it is doing, the setting, lighting, camera angle/lens.
  For an abstract topic, pick a concrete visual of THAT topic
  (e.g. for CO2 / carbon: smokestacks, forests, wind turbines, a city skyline
  under clean air).
  Use plain visual nouns, not abstract ideas ("growth", "synergy").
  Never ask for text, words, signs, labels, charts, screens or logos in
  the picture, and never put words in quotes.
- Do not invent numbers or claims that are not in the post."""


def _words(text: str, limit: int) -> str:
    words = text.split()
    clipped = " ".join(words[:limit])
    return clipped.rstrip(".,;:") + ("…" if len(words) > limit else "")


def _mock_copy(post: dict[str, Any], profile: dict[str, Any]) -> dict[str, str]:
    title = str(post.get("title") or post.get("hook") or "Your next step")
    title = re.sub(r"^[^:]{1,40}:\s*", "", title) or title  # drop "Brand: " prefixes
    hook = str(post.get("hook") or "")
    # A button needs a short label; long sentence-style CTAs fall back.
    candidates = [str(post.get("cta") or ""), str(profile.get("preferred_cta") or "")]
    cta = next((c.strip().rstrip(".!") for c in candidates if c and len(c.split()) <= 4), "Learn more")
    # The picture follows the topic; the brand's general visual style is added later.
    concept = concrete_scene(topic_subject(post_topic(post))) or title
    return {
        "headline": _words(title, 10),
        "subtitle": _words(hook, 18) if hook and hook != title else "",
        "cta": cta[:1].upper() + cta[1:],
        "image_brief": concept,
    }


def post_topic(post: dict[str, Any]) -> str:
    """What the post is about: the topic it was written for, else its title without "Brand: "."""

    topic = str(post.get("topic") or "").strip()
    if topic:
        return topic
    title = str(post.get("title") or "")
    return re.sub(r"^[^:]{1,40}:\s*", "", title) or title


async def poster_copy(post: dict[str, Any], profile: dict[str, Any]) -> dict[str, str]:
    if get_settings().mock_mode:
        return _mock_copy(post, profile)

    post_text = (
        f"TOPIC: {post_topic(post)}\n"
        f"Title: {post.get('title', '')}\n"
        f"Hook: {post.get('hook', '')}\n"
        f"Body: {str(post.get('body', ''))[:2500]}\n"
        f"CTA: {post.get('cta', '')}\n"
        f"Visual idea from the writer: {post.get('visual_concept', '')}\n"
    )
    response = await get_ai_manager().generate_json(
        instructions=render(POSTER_COPY_SYSTEM, profile),
        input_text=(
            f"Write the poster copy and image brief for this {company_name(profile)} "
            f"LinkedIn post.\n\n{brand_block(profile)}\n\nPOST:\n{post_text}"
        ),
        schema_name="poster_copy",
        schema=POSTER_COPY_SCHEMA,
    )
    data = response.data or {}
    return {
        "headline": _words(str(data.get("headline", "")), 12),
        "subtitle": _words(str(data.get("subtitle", "")), 22),
        "cta": _words(str(data.get("cta", "")), 5).rstrip("…"),
        # Small models drift to the company's industry: keep the topic in the picture.
        "image_brief": ensure_subject(str(data.get("image_brief", ""))[:600], post_topic(post)),
    }

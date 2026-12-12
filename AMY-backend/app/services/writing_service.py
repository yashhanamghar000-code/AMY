"""
Writing tools for a post: variations, tone rewrite, hook ideas, hashtag
scores, carousel slides, repurposing an article and learning the brand voice.

Every AI tool has a deterministic mock branch (MOCK_MODE) and a real branch
through ``get_ai_manager().generate_json`` with a strict schema. Prompts and
model output are never logged.

Hashtag scoring is deliberately *not* AI and uses no reach data: it rates
each tag against the post text and the brand profile and says so.
"""

import re
from typing import Any

from app.agents.brand import brand_block, company_name, render
from app.ai.manager import get_ai_manager
from app.core.config import get_settings

TONES: dict[str, str] = {
    "professional": "Professional: clear, confident, precise, no slang",
    "friendly": "Friendly: warm, conversational, simple words, speaks to 'you'",
    "bold": "Bold: short punchy sentences, strong opinion, direct challenge",
    "storytelling": "Storytelling: a short real-feeling scene first, then the lesson",
}

VARIATION_STYLES: dict[str, str] = {
    "short": "Short: under 60 words, one idea, one line per sentence",
    "story": "Story: opens with a concrete moment, 120-200 words, lesson at the end",
    "list": "List: a one-line intro, then 3-5 numbered practical points",
}

WRITER_SYSTEM = """You are the LinkedIn writer of {company} ({industry}).
Write in the company's brand voice for its target audience.
Never invent statistics, customers, quotes or results that are not in the input.
No hashtags inside the body. Few or no emojis. Return only the requested JSON."""


def _s(value: Any, limit: int) -> str:
    return " ".join(str(value or "").split())[:limit] if limit < 400 else str(value or "")[:limit].strip()


def _post_text(post: dict[str, Any]) -> str:
    return (
        f"Title: {post.get('title', '')}\n"
        f"Hook: {post.get('hook', '')}\n"
        f"Body: {str(post.get('body', ''))[:3000]}\n"
        f"CTA: {post.get('cta', '')}\n"
    )


async def _json(profile: dict[str, Any], task: str, schema_name: str, schema: dict) -> dict[str, Any]:
    response = await get_ai_manager().generate_json(
        instructions=render(WRITER_SYSTEM, profile),
        input_text=f"{task}\n\n{brand_block(profile)}",
        schema_name=schema_name,
        schema=schema,
    )
    return response.data or {}


def _obj(properties: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


STR = {"type": "string"}
STR_LIST = {"type": "array", "items": STR}
DRAFT = _obj({"hook": STR, "body": STR, "cta": STR})


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text or "") if s.strip()]


def _first_sentence(text: str, fallback: str = "") -> str:
    parts = _sentences(text)
    return parts[0] if parts else fallback


def _clean_draft(data: dict[str, Any], post: dict[str, Any]) -> dict[str, str]:
    return {
        "hook": _s(data.get("hook") or post.get("hook"), 300),
        "body": _s(data.get("body") or post.get("body"), 3000),
        "cta": _s(data.get("cta") or post.get("cta"), 300),
    }


# ---------------------------------------------------------------------------
# B6 variations, B7 tone
# ---------------------------------------------------------------------------


def normalize_tone(tone: str | None) -> str | None:
    tone = (tone or "").strip().lower()
    return tone if tone in TONES else None


def _mock_variation(post: dict[str, Any], style: str) -> dict[str, str]:
    hook = str(post.get("hook") or post.get("title") or "")
    points = [s for s in _sentences(str(post.get("body") or "")) if len(s) > 3]
    if style == "short":
        body = "\n".join(points[:2]) or hook
    elif style == "list":
        items = [re.sub(r"^\d+[.)]\s*", "", p) for p in points[:5]] or [hook]
        body = "Three things we keep coming back to:\n\n" + "\n".join(
            f"{i}. {p}" for i, p in enumerate(items, 1)
        )
    else:
        body = "Last week a customer asked us a simple question.\n\n" + "\n\n".join(points[:4])
    return {"hook": hook, "body": body, "cta": str(post.get("cta") or "")}


async def variations(
    post: dict[str, Any], profile: dict[str, Any], tone: str | None = None
) -> list[dict[str, str]]:
    tone = normalize_tone(tone)
    if get_settings().mock_mode:
        drafts = {style: _mock_variation(post, style) for style in VARIATION_STYLES}
    else:
        schema = _obj({style: DRAFT for style in VARIATION_STYLES})
        styles = "\n".join(f"- {k}: {v}" for k, v in VARIATION_STYLES.items())
        tone_line = f"Tone for all three: {TONES[tone]}\n" if tone else ""
        data = await _json(
            profile,
            "Rewrite this LinkedIn post in three different formats. Keep the facts and the "
            f"message; change the structure.\n{styles}\n{tone_line}\nPOST:\n{_post_text(post)}",
            "post_variations",
            schema,
        )
        drafts = {style: data.get(style) or {} for style in VARIATION_STYLES}
    return [
        {"style": style, "label": VARIATION_STYLES[style].split(":")[0], **_clean_draft(d, post)}
        for style, d in drafts.items()
    ]


async def rewrite_tone(post: dict[str, Any], profile: dict[str, Any], tone: str) -> dict[str, str]:
    tone_key = normalize_tone(tone)
    if not tone_key:
        raise ValueError("Unknown tone.")
    if get_settings().mock_mode:
        hook = str(post.get("hook") or "")
        prefix = {
            "professional": "",
            "friendly": "Quick thought for you: ",
            "bold": "Hard truth: ",
            "storytelling": "It started with one conversation. ",
        }[tone_key]
        data = {"hook": prefix + hook, "body": post.get("body"), "cta": post.get("cta")}
    else:
        data = await _json(
            profile,
            f"Rewrite this LinkedIn post in this tone: {TONES[tone_key]}.\n"
            f"Keep the facts, length and structure roughly the same.\n\nPOST:\n{_post_text(post)}",
            "tone_rewrite",
            DRAFT,
        )
    return {"tone": tone_key, **_clean_draft(data, post)}


# ---------------------------------------------------------------------------
# B8 hooks
# ---------------------------------------------------------------------------

HOOK_STYLES = ("question", "contrarian", "number", "story", "how-to")


async def hooks(post: dict[str, Any], profile: dict[str, Any]) -> list[dict[str, str]]:
    if get_settings().mock_mode:
        topic = str(post.get("topic") or post.get("title") or "this").rstrip(".")
        topic = re.sub(r"^[^:]{1,40}:\s*", "", topic)
        items = [
            f"What would change if your team got {topic.lower()} right this quarter?",
            f"Most advice about {topic.lower()} is backwards.",
            f"3 small changes that make {topic.lower()} work in practice.",
            f"Last month one conversation changed how we think about {topic.lower()}.",
            f"How to start with {topic.lower()} in one afternoon.",
        ]
    else:
        schema = _obj({"hooks": {"type": "array", "items": _obj({"style": STR, "text": STR})}})
        data = await _json(
            profile,
            "Write 5 alternative opening lines (hooks) for this LinkedIn post, one per style: "
            f"{', '.join(HOOK_STYLES)}. Max 20 words each. A number hook may only use numbers "
            f"that appear in the post.\n\nPOST:\n{_post_text(post)}",
            "post_hooks",
            schema,
        )
        items = [str((h or {}).get("text", "")) for h in (data.get("hooks") or [])][:5]
    return [
        {"style": HOOK_STYLES[i] if i < len(HOOK_STYLES) else "other", "text": _s(text, 250)}
        for i, text in enumerate(items)
        if str(text).strip()
    ]


# ---------------------------------------------------------------------------
# B10 hashtag scoring (no AI, no reach data)
# ---------------------------------------------------------------------------

BROAD_TAGS = {
    "business", "success", "motivation", "linkedin", "innovation", "leadership", "marketing",
    "technology", "tech", "ai", "entrepreneur", "entrepreneurship", "startup", "management",
    "inspiration", "growth", "sales", "news", "career", "hiring", "data",
}
_TAG_OK = re.compile(r"^#[A-Za-z0-9_]{2,60}$")


def _tag_words(tag: str) -> list[str]:
    core = tag.lstrip("#")
    parts = re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", core) or [core]
    return [p.lower() for p in parts if p]


def _tokens(*texts: Any) -> set[str]:
    words: set[str] = set()
    for text in texts:
        if isinstance(text, (list, tuple)):
            text = " ".join(str(t) for t in text)
        words.update(w for w in re.findall(r"[a-z0-9]+", str(text or "").lower()) if len(w) > 2)
    return words


def _stem(word: str) -> str:
    for suffix in ("ing", "ers", "er", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def to_hashtag(text: str) -> str:
    words = re.findall(r"[A-Za-z0-9]+", text or "")
    return "#" + "".join(w[:1].upper() + w[1:] for w in words[:4]) if words else ""


def score_hashtags(
    post: dict[str, Any], profile: dict[str, Any], tags: list[str] | None = None
) -> dict[str, Any]:
    tags = [t.strip() for t in (tags if tags is not None else post.get("hashtags") or []) if t.strip()]
    tags = [t if t.startswith("#") else f"#{t}" for t in tags]
    text = _tokens(post.get("title"), post.get("hook"), post.get("body"), post.get("keywords"),
                   post.get("topic"))
    stems = {_stem(w) for w in text}
    preferred = {p.lower().lstrip("#") for p in profile.get("preferred_hashtags") or []}
    pillars = {_stem(w) for w in _tokens(profile.get("content_pillars"), profile.get("services"))}

    results = []
    for tag in tags[:15]:
        reasons: list[str] = []
        if not _TAG_OK.match(tag):
            results.append({"tag": tag, "score": 0, "verdict": "replace",
                            "reasons": ["Not a valid hashtag: use letters and digits only, no spaces."]})
            continue
        score = 40
        words = _tag_words(tag)
        hits = [w for w in words if _stem(w) in stems]
        if words and len(hits) == len(words):
            score += 35
            reasons.append("Matches what the post is about.")
        elif hits:
            score += 20
            reasons.append("Partly matches the post text.")
        else:
            score -= 15
            reasons.append("The post text does not mention this topic.")
        if tag.lstrip("#").lower() in preferred:
            score += 20
            reasons.append("One of your brand's preferred hashtags.")
        elif any(_stem(w) in pillars for w in words):
            score += 10
            reasons.append("Fits one of your content pillars or services.")
        if tag.lstrip("#").lower() in BROAD_TAGS:
            score -= 15
            reasons.append("Very broad tag; a more specific one describes the post better.")
        if len(tag) > 26:
            score -= 10
            reasons.append("Long tag; shorter tags are easier to read.")
        core = tag.lstrip("#")
        if len(words) == 1 and len(core) > 12 and core.islower():
            score -= 5
            reasons.append("Write multi-word tags in CamelCase (easier to read, screen-reader friendly).")
        score = max(0, min(100, score))
        verdict = "keep" if score >= 60 else "consider" if score >= 40 else "replace"
        results.append({"tag": tag, "score": score, "verdict": verdict, "reasons": reasons})

    present = {t.lower() for t in tags}
    candidates = [f"#{p.lstrip('#')}" for p in profile.get("preferred_hashtags") or []]
    candidates += [to_hashtag(k) for k in post.get("keywords") or []]
    candidates += [to_hashtag(p) for p in profile.get("content_pillars") or []]
    suggestions: list[str] = []
    for cand in candidates:
        if cand and _TAG_OK.match(cand) and cand.lower() not in present and cand not in suggestions:
            suggestions.append(cand)
    advice = []
    if len(tags) > 5:
        advice.append(f"You have {len(tags)} hashtags; AMY suggests 3-5 focused ones.")
    if not tags:
        advice.append("No hashtags yet; add 3-5 that describe the post.")
    return {
        "scores": results,
        "suggestions": suggestions[:5],
        "advice": advice,
        "basis": "Scored against your post text and brand profile only, not live LinkedIn reach data.",
    }


# ---------------------------------------------------------------------------
# B9 carousel slide text
# ---------------------------------------------------------------------------


async def carousel_slides(
    post: dict[str, Any], profile: dict[str, Any], count: int = 6
) -> list[dict[str, str]]:
    count = max(5, min(8, count))
    if get_settings().mock_mode:
        title = re.sub(r"^[^:]{1,40}:\s*", "", str(post.get("title") or post.get("hook") or ""))
        body = _sentences(str(post.get("body") or ""))
        points = [re.sub(r"^\d+[.)]\s*", "", s) for s in body if len(s) > 3]
        slides = [{"title": title, "body": str(post.get("hook") or "")}]
        for i, point in enumerate(points[: count - 2], 1):
            slides.append({"title": f"Step {i}", "body": point})
        while len(slides) < count - 1:
            takeaway = _first_sentence(str(post.get("hook") or ""), title)
            slides.append({"title": "Key takeaway", "body": takeaway})
        slides.append({"title": "Your turn", "body": str(post.get("cta") or "What do you think?")})
    else:
        schema = _obj({"slides": {"type": "array", "items": _obj({"title": STR, "body": STR})}})
        data = await _json(
            profile,
            f"Turn this LinkedIn post into a carousel of exactly {count} slides. Slide 1 is the "
            "cover (title = the promise, body = one short line). The last slide is the call to "
            "action. Each title max 8 words, each body max 30 words. Use only facts from the "
            f"post.\n\nPOST:\n{_post_text(post)}",
            "carousel_slides",
            schema,
        )
        slides = [
            {"title": str(s.get("title", "")), "body": str(s.get("body", ""))}
            for s in (data.get("slides") or [])
            if isinstance(s, dict)
        ][:count]
    return [
        {"title": _s(s["title"], 90), "body": _s(s["body"], 260)}
        for s in slides
        if s["title"].strip() or s["body"].strip()
    ]


# ---------------------------------------------------------------------------
# B11 repurpose an article
# ---------------------------------------------------------------------------

ANGLES = ("key insight", "practical how-to", "opinion / lesson", "question to the audience", "summary")


async def repurpose(
    article: dict[str, str], profile: dict[str, Any], count: int = 3
) -> list[dict[str, Any]]:
    """``article``: {title, text, url}. Returns post drafts (not saved)."""

    count = max(1, min(5, count))
    title = _s(article.get("title"), 200) or "the article"
    text = str(article.get("text") or "")[:8000]
    if get_settings().mock_mode:
        points = [s for s in _sentences(text) if len(s) > 20] or [title]
        drafts = []
        for i in range(count):
            angle = ANGLES[i % len(ANGLES)]
            point = points[i % len(points)]
            drafts.append({
                "title": f"{title} ({angle})",
                "hook": _s(point, 200),
                "body": f"From our reading of \"{title}\":\n\n{point}\n\n"
                        f"Here is how {company_name(profile)} looks at it.",
                "cta": profile.get("preferred_cta") or "What is your take?",
                "hashtags": list(profile.get("preferred_hashtags") or [])[:3],
                "angle": angle,
            })
    else:
        item = _obj({"angle": STR, "title": STR, "hook": STR, "body": STR, "cta": STR,
                     "hashtags": STR_LIST})
        schema = _obj({"posts": {"type": "array", "items": item}})
        data = await _json(
            profile,
            f"Repurpose this article into {count} different LinkedIn posts, each with a different "
            f"angle (choose from: {', '.join(ANGLES)}). Write in our own words (do not copy "
            "sentences), credit the article as the source in the body, use only facts from the "
            f"article, max 5 hashtags each.\n\nARTICLE TITLE: {title}\nARTICLE TEXT:\n{text}",
            "repurposed_posts",
            schema,
        )
        drafts = [p for p in (data.get("posts") or []) if isinstance(p, dict)][:count]
    out = []
    for d in drafts:
        tags = [t if str(t).startswith("#") else f"#{t}" for t in (d.get("hashtags") or []) if str(t).strip()]
        out.append({
            "title": _s(d.get("title"), 200) or title,
            "hook": _s(d.get("hook"), 300),
            "body": _s(d.get("body"), 3000),
            "cta": _s(d.get("cta"), 300),
            "hashtags": [_s(t, 60) for t in tags][:5],
            "angle": _s(d.get("angle"), 60),
        })
    return [d for d in out if d["body"]]


# ---------------------------------------------------------------------------
# B12 brand voice learning
# ---------------------------------------------------------------------------

_EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")


def voice_stats(samples: list[str]) -> dict[str, Any]:
    """Measurable facts about the sample posts (shown to the user as-is)."""

    texts = [s for s in samples if s.strip()]
    sentences = [s for t in texts for s in _sentences(t)]
    words = [w for t in texts for w in t.split()]
    n = max(1, len(texts))
    lower = [w.lower().strip(".,!?:;") for w in words]
    return {
        "posts": len(texts),
        "avg_words_per_post": round(len(words) / n),
        "avg_words_per_sentence": round(len(words) / max(1, len(sentences)), 1),
        "questions_per_post": round(sum(t.count("?") for t in texts) / n, 1),
        "emojis_per_post": round(sum(len(_EMOJI.findall(t)) for t in texts) / n, 1),
        "hashtags_per_post": round(sum(len(re.findall(r"#\w+", t)) for t in texts) / n, 1),
        "uses_lists": sum(1 for t in texts if re.search(r"^\s*(\d+[.)]|[-•])\s", t, re.M)) >= max(1, n // 3),
        "first_person_plural": sum(lower.count(w) for w in ("we", "our", "us")),
        "first_person_singular": sum(lower.count(w) for w in ("i", "my", "me")),
        "second_person": sum(lower.count(w) for w in ("you", "your")),
    }


def _mock_voice(stats: dict[str, Any], samples: list[str]) -> dict[str, Any]:
    length = "short" if stats["avg_words_per_sentence"] < 14 else "longer, explanatory"
    person = "we/our" if stats["first_person_plural"] >= stats["first_person_singular"] else "I/my"
    do = [f"Write {length} sentences (about {stats['avg_words_per_sentence']} words).",
          f"Speak as '{person}' and address the reader as 'you'."
          if stats["second_person"] else f"Speak as '{person}'."]
    if stats["uses_lists"]:
        do.append("Use numbered or bulleted lists for practical points.")
    if stats["questions_per_post"] >= 1:
        do.append("Ask the reader a question.")
    dont = ["Don't use emojis."] if stats["emojis_per_post"] < 0.5 else []
    if stats["hashtags_per_post"] <= 3:
        dont.append("Don't add more than 3 hashtags.")
    phrases = [_first_sentence(s)[:120] for s in samples[:3] if _first_sentence(s)]
    return {
        "summary": f"{length.capitalize()} sentences, {person} voice, "
                   f"{'list-based, ' if stats['uses_lists'] else ''}practical and direct.",
        "do": do,
        "dont": dont,
        "example_phrases": phrases,
    }


async def learn_voice(samples: list[str], profile: dict[str, Any]) -> dict[str, Any]:
    samples = [s.strip()[:3000] for s in samples if s and s.strip()][:10]
    if len(samples) < 3:
        raise ValueError("Paste at least 3 of your posts.")
    stats = voice_stats(samples)
    if get_settings().mock_mode:
        data = _mock_voice(stats, samples)
    else:
        schema = _obj({"summary": STR, "do": STR_LIST, "dont": STR_LIST, "example_phrases": STR_LIST})
        joined = "\n\n---\n\n".join(samples)
        response = await get_ai_manager().generate_json(
            instructions=(
                "You are a brand-voice analyst. Describe how these LinkedIn posts are written "
                "(not what they are about): sentence length, person, tone, structure, words they "
                "like and avoid. Base every rule on the samples and the measured facts. "
                "example_phrases: 3-6 short phrases copied from the samples that typify the voice. "
                "Return only JSON."
            ),
            input_text=f"MEASURED FACTS: {stats}\n\nSAMPLE POSTS:\n{joined}",
            schema_name="brand_voice",
            schema=schema,
        )
        data = response.data or {}
    corpus = " ".join(samples).lower()
    phrases = [
        _s(p, 160) for p in (data.get("example_phrases") or [])
        # only phrases that really appear in the samples
        if str(p).strip() and str(p).strip().lower()[:40] in corpus
    ][:6]
    do = [_s(x, 200) for x in (data.get("do") or []) if str(x).strip()][:8]
    dont = [_s(x, 200) for x in (data.get("dont") or []) if str(x).strip()][:8]
    summary = _s(data.get("summary"), 400)
    brand_voice = "\n".join(
        [summary]
        + [f"Do: {x}" for x in do]
        + [f"Don't: {x}" for x in dont]
    ).strip()[:2000]
    return {
        "summary": summary,
        "do": do,
        "dont": dont,
        "example_phrases": phrases,
        "stats": stats,
        "brand_voice": brand_voice,
    }

"""
Turns an image brief into SDXL prompts.

SDXL follows short, comma-separated descriptions best. The builder adds the
chosen style, the brand's visual style and colours, composition hints that
leave room for the text overlay, and a negative prompt that keeps text and
logos out of the picture (the poster composer draws the real text).
"""

import re
from dataclasses import dataclass
from typing import Any

from app.services.poster.layouts import DEFAULT_NEGATIVE, STYLES, normalize_style

QUALITY = "high quality, detailed, sharp focus, professional lighting"

# Where the text panel sits for each layout -> keep that area calm.
COMPOSITION = {
    "bottom_band": "main subject in the upper half, calm lower area",
    "left_panel": "main subject on the right side",
    "centered": "subject softly in the background, uncluttered centre",
    "top_banner": "main subject in the lower half",
    "quote": "calm, soft, uncluttered background",
    "stat": "main subject in the upper half",
    "chart": "simple uncluttered background",
}


@dataclass(frozen=True)
class ImagePrompt:
    positive: str
    negative: str
    style: str


def _clean(text: str, limit: int = 400) -> str:
    return " ".join(str(text or "").replace("\n", " ").split())[:limit].strip(" ,.")


# SDXL tries to paint anything in quotes or anything described as text, and
# renders it as gibberish letters. The composer adds the real words later.
# (Only double quotes: single quotes are usually apostrophes, "team's desk".)
_QUOTED = re.compile(r"[\"\u201c\u201d`][^\"\u201c\u201d`]{1,80}[\"\u201c\u201d`]")
_FILLER = re.compile(
    r"\b(?:a|an|the|of|with)\s+"
    r"(?=(?:a|an|the|of|with|over|on|in|at|for|and|showing)\b|[,.;]|$)",
    re.IGNORECASE,
)
_TEXT_CLAUSE = re.compile(
    r"\b(?:with|showing|that says|saying|reading|labelled|labeled|titled|featuring)\s+"
    r"(?:the\s+|a\s+|an\s+)?(?:words?|text|headline|title|caption|slogan|logo|label|sign|"
    r"tagline|hashtags?|letters?)\b",
    re.IGNORECASE,
)
_TEXT_WORDS = re.compile(
    r"\b(?:text|words?|headline|caption|slogan|logo|logos|letters|typography|hashtags?|"
    r"watermark|infographic|chart|graph|poster|banner|flyer|signage)\b",
    re.IGNORECASE,
)


def clean_brief(brief: str) -> str:
    """Remove quoted words and requests for text/logos from an image brief."""

    text = _QUOTED.sub(" ", str(brief or ""))
    text = _TEXT_CLAUSE.sub(" ", text)
    text = _TEXT_WORDS.sub(" ", text)
    text = _FILLER.sub(" ", text)
    text = re.sub(r"^\s*(?:of|with|and|over|on|in)\s+", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+([,.;])", r"\1", text)
    text = re.sub(r"([,.;])\s*([,.;])+", r"\1", text)
    return _clean(text)


def build_image_prompt(
    brief: str,
    *,
    style: str | None = None,
    layout: str = "bottom_band",
    profile: dict[str, Any] | None = None,
    extra_negative: str = "",
) -> ImagePrompt:
    profile = profile or {}
    style = normalize_style(style)
    parts = [
        clean_brief(brief) or "abstract professional business background",
        STYLES[style],
        COMPOSITION.get(layout, ""),
    ]
    visual = _clean(profile.get("visual_style") or "", 150)
    if visual:
        parts.append(visual)
    colors = [c for c in (profile.get("brand_colors") or []) if isinstance(c, str)][:2]
    if colors:
        parts.append("colour palette inspired by " + " and ".join(colors))
    parts.append(QUALITY)
    parts.append("no text, no logo")

    negative = DEFAULT_NEGATIVE
    if extra_negative.strip():
        negative = f"{_clean(extra_negative, 200)}, {negative}"
    return ImagePrompt(
        positive=", ".join(part for part in parts if part),
        negative=negative,
        style=style,
    )

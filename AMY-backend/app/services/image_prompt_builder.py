"""
Turns an image brief into SDXL prompts.

SDXL follows short, comma-separated descriptions best. The builder adds the
chosen style, the brand's colours (as names), composition hints that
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


# Words that ask for a post or announce something; they are not things to paint.
_ASK = re.compile(
    r"^\s*(?:please\s+)?(?:write|create|make|generate|draft|design|prepare)\s+(?:me\s+)?"
    r"(?:(?:a|an|the|one)\s+)?(?:linkedin\s+)?(?:post|poster|image|picture|banner|carousel|"
    r"announcement)?s?\s*(?:about|on|for|announcing|regarding)?\s*",
    re.IGNORECASE,
)
_NOT_VISUAL = re.compile(
    r"\b(?:coming\s+soon|stay\s+tuned|sneak\s+peek|now\s+live|available\s+now|is\s+here|"
    r"launch(?:ing|es|ed)?|announc\w*|teaser|soon|new|our|we|us|linkedin|post|posts|poster|"
    r"about|for|the|a|an|and|of|to|in|on|with|is|are|will|be|this|that|its|it's|it)\b",
    re.IGNORECASE,
)


def topic_subject(topic: str, limit: int = 8) -> str:
    """The paintable subject of a topic: "Write a post: Carbon CO2 coming soon!" -> "carbon co2"."""

    text = _ASK.sub("", str(topic or ""))
    text = _NOT_VISUAL.sub(" ", text)
    words = re.findall(r"[A-Za-z0-9][A-Za-z0-9+&'-]*", text)
    return " ".join(words[:limit]).lower()


def mentions_subject(brief: str, subject: str) -> bool:
    """True if the brief names at least one word of the subject (e.g. "carbon" or "co2")."""

    text = f" {str(brief or '').lower()} "
    for word in subject.split():
        if (len(word) >= 3 or any(c.isdigit() for c in word)) and re.search(
            rf"(?<![a-z0-9]){re.escape(word)}(?![a-z0-9])", text
        ):
            return True
    return False


# Abstract topics SDXL cannot draw from the words alone -> a concrete scene of that topic.
# Each scene names the topic word again so the picture stays recognisably on topic.
_SCENES: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(pattern, re.IGNORECASE), scene)
    for pattern, scene in (
        (r"\b(?:co2|carbon|emissions?|net[- ]?zero|greenhouse|decarboni\w*|climate)\b",
         "tall factory smokestacks releasing grey carbon emissions into the sky beside a lush green forest "
         "and wind turbines, wide angle photo"),
        (r"\b(?:sustainab\w*|renewables?|green energy|clean energy|esg)\b",
         "solar panels and wind turbines in a green landscape under a clear blue sky, clean energy, "
         "wide angle photo"),
        (r"\b(?:ai|artificial intelligence|machine learning|genai|llms?)\b",
         "glowing blue neural network of light lines and nodes over a dark background, "
         "artificial intelligence concept"),
        (r"\b(?:cyber\w*|security|ransomware|phishing)\b",
         "glowing padlock of light above a dark circuit board, cyber security concept, close-up"),
        (r"\b(?:data|analytics|big data)\b",
         "streams of glowing data particles flowing over a dark background, analytics concept"),
    )
)


def concrete_scene(subject: str) -> str:
    """A scene SDXL can paint for the subject: "carbon co2" -> smokestacks and forest; else the subject."""

    for pattern, scene in _SCENES:
        if pattern.search(subject or ""):
            return scene
    return f"{subject}, realistic photo of {subject}" if subject else ""


def ensure_subject(brief: str, topic: str) -> str:
    """Keep the picture on topic: a brief that drifted away from the topic is replaced by a scene of it."""

    subject = topic_subject(topic)
    if not subject or mentions_subject(brief, subject):
        return brief
    return concrete_scene(subject)


# SDXL does not understand hex codes; name the nearest colour instead.
_COLOUR_NAMES = {
    "black": (20, 20, 20), "white": (245, 245, 245), "grey": (128, 128, 128),
    "dark grey": (64, 64, 64), "red": (220, 38, 38), "dark red": (127, 29, 29),
    "orange": (249, 115, 22), "amber": (245, 158, 11), "yellow": (250, 204, 21),
    "lime green": (132, 204, 22), "green": (22, 163, 74), "dark green": (20, 83, 45),
    "teal": (13, 148, 136), "cyan": (6, 182, 212), "sky blue": (56, 189, 248),
    "blue": (37, 99, 235), "navy blue": (30, 58, 138), "dark blue": (15, 40, 70),
    "purple": (126, 34, 206), "violet": (139, 92, 246), "magenta": (217, 70, 239),
    "pink": (236, 72, 153), "brown": (120, 72, 30), "beige": (225, 210, 180),
}


def colour_name(value: str) -> str:
    """"#0f3d5e" -> "dark blue"; names ("teal") are kept; anything else -> ""."""

    text = str(value or "").strip()
    match = re.fullmatch(r"#?([0-9a-fA-F]{6}|[0-9a-fA-F]{3})", text)
    if not match:
        return text.lower() if re.fullmatch(r"[A-Za-z ]{3,20}", text) else ""
    code = match.group(1)
    if len(code) == 3:
        code = "".join(c * 2 for c in code)
    r, g, b = (int(code[i : i + 2], 16) for i in (0, 2, 4))
    return min(_COLOUR_NAMES, key=lambda n: sum((a - b_) ** 2 for a, b_ in zip(_COLOUR_NAMES[n], (r, g, b))))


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
    # The brand's general visual style (often its industry) is not added: SDXL-Lightning
    # follows few words, and the picture must show the post's topic.
    names = [colour_name(c) for c in (profile.get("brand_colors") or []) if isinstance(c, str)]
    colors = list(dict.fromkeys(n for n in names if n))[:2]
    if colors:
        parts.append(" and ".join(colors) + " colour accents")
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

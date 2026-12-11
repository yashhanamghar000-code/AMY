"""
Turns an image brief into SDXL prompts.

SDXL follows short, comma-separated descriptions best. The builder adds the
chosen style, the brand's visual style and colours, composition hints that
leave room for the text overlay, and a negative prompt that keeps text and
logos out of the picture (the poster composer draws the real text).
"""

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
}


@dataclass(frozen=True)
class ImagePrompt:
    positive: str
    negative: str
    style: str


def _clean(text: str, limit: int = 400) -> str:
    return " ".join(str(text or "").replace("\n", " ").split())[:limit].strip(" ,.")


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
        _clean(brief) or "abstract professional business background",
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

    negative = DEFAULT_NEGATIVE
    if extra_negative.strip():
        negative = f"{_clean(extra_negative, 200)}, {negative}"
    return ImagePrompt(
        positive=", ".join(part for part in parts if part),
        negative=negative,
        style=style,
    )

"""
Company (brand) profile of a workspace.

Filled in by each customer during onboarding and used by every agent to
write in that company's voice. No company is hardcoded in the code.
"""

import re
from typing import Any

LIST_FIELDS = (
    "target_audience",
    "services",
    "content_pillars",
    "preferred_hashtags",
    "topics_to_avoid",
    "competitors",
    "brand_colors",
    "voice_examples",
)

TEXT_FIELDS = (
    "company_name",
    "website",
    "industry",
    "description",
    "brand_voice",
    "preferred_cta",
    "visual_style",
    "language",
    "region",
    "logo_asset_id",
)

EMPTY_PROFILE: dict[str, Any] = {
    **{field: "" for field in TEXT_FIELDS},
    **{field: [] for field in LIST_FIELDS},
    "language": "English",
}

# Fields that must be filled before onboarding counts as complete.
REQUIRED_FOR_ONBOARDING = (
    "company_name",
    "industry",
    "description",
    "target_audience",
    "brand_voice",
)

MAX_TEXT = 2000
MAX_ITEMS = 25
MAX_ITEM_LEN = 200


def _clean_list(value: Any) -> list[str]:
    if isinstance(value, str):
        value = [part for part in value.replace("\n", ",").split(",")]
    if not isinstance(value, (list, tuple)):
        return []
    items: list[str] = []
    for item in value:
        text = str(item).strip()[:MAX_ITEM_LEN]
        if text and text not in items:
            items.append(text)
    return items[:MAX_ITEMS]


_HEX = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def _clean_colors(values: list[str]) -> list[str]:
    """Keep valid hex colours as #rrggbb (max 4: primary, accent, ...)."""

    colors: list[str] = []
    for value in values:
        match = _HEX.match(value.strip())
        if not match:
            continue
        hex_value = match.group(1)
        if len(hex_value) == 3:
            hex_value = "".join(ch * 2 for ch in hex_value)
        color = f"#{hex_value.lower()}"
        if color not in colors:
            colors.append(color)
    return colors[:4]


def normalize_profile(data: dict[str, Any]) -> dict[str, Any]:
    """Return a profile with every known field, trimmed and bounded."""

    profile = dict(EMPTY_PROFILE)
    for field in TEXT_FIELDS:
        if field in data and data[field] is not None:
            profile[field] = str(data[field]).strip()[:MAX_TEXT]
    for field in LIST_FIELDS:
        if field in data:
            profile[field] = _clean_list(data[field])
    profile["brand_colors"] = _clean_colors(profile.get("brand_colors") or [])
    if not profile["language"]:
        profile["language"] = "English"
    return profile


def missing_onboarding_fields(profile: dict[str, Any]) -> list[str]:
    return [field for field in REQUIRED_FOR_ONBOARDING if not profile.get(field)]

"""
Company (brand) profile of a workspace.

Filled in by each customer during onboarding and used by every agent to
write in that company's voice. No company is hardcoded in the code.
"""

from typing import Any

LIST_FIELDS = (
    "target_audience",
    "services",
    "content_pillars",
    "preferred_hashtags",
    "topics_to_avoid",
    "competitors",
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


def normalize_profile(data: dict[str, Any]) -> dict[str, Any]:
    """Return a profile with every known field, trimmed and bounded."""

    profile = dict(EMPTY_PROFILE)
    for field in TEXT_FIELDS:
        if field in data and data[field] is not None:
            profile[field] = str(data[field]).strip()[:MAX_TEXT]
    for field in LIST_FIELDS:
        if field in data:
            profile[field] = _clean_list(data[field])
    if not profile["language"]:
        profile["language"] = "English"
    return profile


def missing_onboarding_fields(profile: dict[str, Any]) -> list[str]:
    return [field for field in REQUIRED_FOR_ONBOARDING if not profile.get(field)]

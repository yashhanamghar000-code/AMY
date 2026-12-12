"""
Brand context for agents.

Every agent writes for the company of the current workspace, described
by the profile its team filled in during onboarding. Nothing here names
a specific company.
"""

from typing import Any

from app.repositories import get_store


async def load_profile() -> dict[str, Any]:
    return await get_store().get_company_profile()


def company_name(profile: dict[str, Any]) -> str:
    return profile.get("company_name") or "the company"


def _join(items: Any) -> str:
    if isinstance(items, (list, tuple)):
        return ", ".join(str(item) for item in items if item) or "-"
    return str(items or "-")


def brand_block(profile: dict[str, Any]) -> str:
    """Company profile as a compact prompt section."""

    return f"""COMPANY PROFILE
Company: {company_name(profile)}
Website: {profile.get("website") or "-"}
Industry: {profile.get("industry") or "-"}
Region: {profile.get("region") or "-"}
Description: {profile.get("description") or "-"}
Products and services: {_join(profile.get("services"))}
Target audience: {_join(profile.get("target_audience"))}
Content pillars: {_join(profile.get("content_pillars"))}
Brand voice: {profile.get("brand_voice") or "Professional and clear"}
Phrases in our voice: {_join(profile.get("voice_examples"))}
Preferred call to action: {profile.get("preferred_cta") or "-"}
Preferred hashtags: {_join(profile.get("preferred_hashtags"))}
Topics to avoid: {_join(profile.get("topics_to_avoid"))}
Known competitors: {_join(profile.get("competitors"))}
Visual style: {profile.get("visual_style") or "Clean, professional"}
Write in: {profile.get("language") or "English"}"""


def render(template: str, profile: dict[str, Any]) -> str:
    """Fill ``{company}`` / ``{industry}`` placeholders in a system prompt."""

    return template.replace("{company}", company_name(profile)).replace(
        "{industry}", profile.get("industry") or "its industry"
    )

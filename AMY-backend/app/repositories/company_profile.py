"""
Loads the brand / company profile used by the content-producing agents.

The profile is business configuration, so it lives in a JSON file
(default ``AMY-backend/config/company_profile.json``, override with
``COMPANY_PROFILE_PATH``) instead of being hardcoded in Python.
"""

import json
import logging
from pathlib import Path
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)


REQUIRED_KEYS = (
    "company_name",
    "description",
    "industry",
    "target_audience",
    "services",
    "content_pillars",
    "brand_voice",
    "preferred_cta",
    "preferred_hashtags",
    "topics_to_avoid",
    "visual_style",
)

# Neutral fallback so the app still starts when the file is missing.
EMPTY_PROFILE: dict[str, Any] = {
    "company_name": "",
    "description": "",
    "industry": "",
    "target_audience": [],
    "services": [],
    "content_pillars": [],
    "brand_voice": "",
    "preferred_cta": "",
    "preferred_hashtags": [],
    "topics_to_avoid": [],
    "visual_style": "",
}


def load_company_profile(path: Path | None = None) -> dict[str, Any]:
    profile_path = path or get_settings().company_profile_path

    try:
        data = json.loads(Path(profile_path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        logger.warning("Company profile file not found; using an empty profile.")
        return dict(EMPTY_PROFILE)
    except json.JSONDecodeError:
        logger.error("Company profile file is not valid JSON; using an empty profile.")
        return dict(EMPTY_PROFILE)

    return {**EMPTY_PROFILE, **{k: v for k, v in data.items() if k in REQUIRED_KEYS}}

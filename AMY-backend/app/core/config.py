"""
Central application configuration.

All values come from environment variables (or an optional ``.env`` file).
Nothing in this module may contain a real credential: secrets default to
``None`` and are only ever read from the environment at runtime.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# AMY-backend/
BASE_DIR = Path(__file__).resolve().parents[2]

# Repository root (the folder that contains AMY-backend/, AMY-frontend/, ...)
PROJECT_ROOT = BASE_DIR.parent


AIProviderName = Literal[
    "mock",
    "claude",
    "openai",
    "gemini",
    "bedrock",
]

ImageProviderName = Literal[
    "mock",
    "openai",
]


class Settings(BaseSettings):
    # -----------------------------------------------------------------
    # Application
    # -----------------------------------------------------------------

    app_name: str = "CTons AMY"
    app_env: str = "development"
    debug: bool = False

    # When true every agent returns deterministic fake data and no
    # external AI / search / LinkedIn call is made.
    mock_mode: bool = True

    database_url: str = "postgresql+psycopg://amy:amy@localhost:5432/ctons_amy"

    # -----------------------------------------------------------------
    # AI provider layer (see app/ai/)
    # -----------------------------------------------------------------

    ai_provider: AIProviderName = "claude"
    ai_image_provider: ImageProviderName = "mock"

    # Optional override of the provider's default text model.
    ai_model: str | None = None

    ai_timeout_seconds: float = 180.0
    ai_max_retries: int = 2
    ai_max_output_tokens: int = 16000

    # Claude (Anthropic)
    anthropic_api_key: str | None = None
    claude_model: str = "claude-opus-5-5"
    claude_effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"
    claude_refusal_fallback: bool = True

    # OpenAI
    openai_api_key: str | None = None
    openai_model: str = "gpt-5.6"
    openai_reasoning_model: str = "gpt-5.6"
    openai_image_model: str = "gpt-image-2"

    # Gemini (Google)
    gemini_api_key: str | None = None
    gemini_model: str | None = None

    # AWS Bedrock (planned - see app/ai/providers/bedrock.py)
    bedrock_region: str | None = None
    bedrock_model_id: str | None = None

    # -----------------------------------------------------------------
    # LinkedIn
    # -----------------------------------------------------------------

    linkedin_client_id: str | None = None
    linkedin_client_secret: str | None = None
    linkedin_redirect_uri: str = "http://localhost:8000/api/v1/linkedin/oauth/callback"
    linkedin_api_version: str = ""
    linkedin_access_token: str | None = None
    linkedin_author_urn: str | None = None

    # -----------------------------------------------------------------
    # Runtime
    # -----------------------------------------------------------------

    storage_path: Path = BASE_DIR / "storage"

    # JSON file with the brand / company profile used by the content agents.
    company_profile_path: Path = BASE_DIR / "config" / "company_profile.json"

    log_level: str = "INFO"
    timezone: str = "Asia/Kolkata"

    wake_word_provider: str = "mock"
    stt_provider: str = "mock"
    tts_provider: str = "mock"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Require the X-AMY-Client header on state-changing requests
    # (simple CSRF defence for the cookie-less local API).
    require_client_header: bool = True

    task_default_timeout_seconds: int = 120
    task_max_retries: int = 3

    model_config = SettingsConfigDict(
        # Later files win: AMY-backend/.env overrides a repo-root .env.
        env_file=(
            PROJECT_ROOT / ".env",
            BASE_DIR / ".env",
        ),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Blank values in .env (e.g. ``OPENAI_MODEL=``) must not wipe defaults.
    @field_validator(
        "openai_model",
        "openai_reasoning_model",
        "openai_image_model",
        "claude_model",
        mode="before",
    )
    @classmethod
    def _blank_uses_default(cls, value, info):
        if value is None or (isinstance(value, str) and not value.strip()):
            return cls.model_fields[info.field_name].default
        return value

    @field_validator(
        "ai_model",
        "anthropic_api_key",
        "openai_api_key",
        "gemini_api_key",
        "gemini_model",
        "bedrock_region",
        "bedrock_model_id",
        "linkedin_client_id",
        "linkedin_client_secret",
        "linkedin_access_token",
        "linkedin_author_urn",
        mode="before",
    )
    @classmethod
    def _blank_is_none(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]

    @property
    def ai_configured(self) -> bool:
        """True when the selected AI provider has its credentials."""

        if self.ai_provider == "mock":
            return True
        if self.ai_provider == "claude":
            return bool(self.anthropic_api_key)
        if self.ai_provider == "openai":
            return bool(self.openai_api_key)
        if self.ai_provider == "gemini":
            return bool(self.gemini_api_key and self.gemini_model)
        return False


@lru_cache
def get_settings() -> Settings:
    settings = Settings()

    settings.storage_path.mkdir(
        parents=True,
        exist_ok=True,
    )

    return settings

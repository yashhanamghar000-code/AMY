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
# Local dev default: a SQLite file (used when DATABASE_URL is unset or blank).
DEFAULT_DATABASE_URL = f"sqlite+aiosqlite:///{(BASE_DIR / 'storage' / 'amy.db').as_posix()}"

# Repository root (the folder that contains AMY-backend/, AMY-frontend/, ...)
PROJECT_ROOT = BASE_DIR.parent


# Only ever used in development/test; validate_for_runtime() rejects it
# everywhere else.
DEV_SECRET_KEY = "dev-only-insecure-secret-key-change-me-0000"

AIProviderName = Literal[
    "ollama",
    "mock",
    "claude",
    "bedrock",
]

ImageProviderName = Literal[
    "comfyui",
    "mock",
]

SearchProviderName = Literal[
    "duckduckgo",
    "searxng",
    "mock",
]


class Settings(BaseSettings):
    # -----------------------------------------------------------------
    # Application
    # -----------------------------------------------------------------

    app_name: str = "AMY"
    # development | test | staging | production
    app_env: str = "development"
    debug: bool = False

    # When true every agent returns deterministic fake data and no
    # external AI / search / LinkedIn / billing call is made.
    mock_mode: bool = True

    # Public URL of the web app (used for invite links and OAuth returns).
    public_app_url: str = "http://127.0.0.1:5173"

    # -----------------------------------------------------------------
    # Database (SQLite file for local dev; PostgreSQL in Docker/stage/prod)
    # -----------------------------------------------------------------

    database_url: str = DEFAULT_DATABASE_URL
    # Create missing tables at start-up (dev/test). Stage/prod run
    # Alembic migrations instead (see AMY-Deployment/docker/backend).
    db_auto_create: bool = True
    db_pool_size: int = 10
    db_echo: bool = False

    # -----------------------------------------------------------------
    # Accounts and sessions
    # -----------------------------------------------------------------

    # Signs session tokens. Required (and must not be the dev default)
    # outside development/test.
    secret_key: str | None = None
    # Fernet key for stored third-party tokens; derived from
    # SECRET_KEY when not set.
    encryption_key: str | None = None
    session_cookie_name: str = "amy_session"
    session_ttl_hours: int = 72
    # None = secure cookies everywhere except development/test.
    cookie_secure: bool | None = None
    allow_signup: bool = True

    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_redirect_uri: str = "http://127.0.0.1:8000/api/v1/auth/google/callback"

    # -----------------------------------------------------------------
    # Jobs, events and scheduling
    # -----------------------------------------------------------------

    # inprocess: jobs run inside the API process (single instance).
    # redis: jobs go to Redis and run in `python -m app.worker`;
    #        events fan out to every API instance via Redis pub/sub.
    queue_backend: Literal["inprocess", "redis"] = "inprocess"
    redis_url: str | None = None
    worker_concurrency: int = 4
    scheduler_poll_seconds: float = 15.0

    # -----------------------------------------------------------------
    # Abuse protection
    # -----------------------------------------------------------------

    rate_limit_enabled: bool = True
    rate_limit_auth_per_minute: int = 10
    rate_limit_commands_per_minute: int = 30

    # -----------------------------------------------------------------
    # Billing (Stripe). Disabled unless STRIPE_SECRET_KEY is set.
    # -----------------------------------------------------------------

    stripe_secret_key: str | None = None
    stripe_webhook_secret: str | None = None
    stripe_price_pro: str | None = None
    stripe_price_agency: str | None = None

    # -----------------------------------------------------------------
    # File storage for generated images
    # -----------------------------------------------------------------

    storage_backend: Literal["local", "s3"] = "local"
    s3_bucket: str | None = None
    s3_region: str | None = None
    s3_endpoint_url: str | None = None

    # -----------------------------------------------------------------
    # E-mail (invitations). Without SMTP the invite link is shown to
    # the admin who created it.
    # -----------------------------------------------------------------

    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None
    smtp_starttls: bool = True
    # E-mail approvers when posts wait for approval (needs SMTP above).
    notification_emails: bool = True

    metrics_enabled: bool = True

    # -----------------------------------------------------------------
    # AI provider layer (see app/ai/)
    # -----------------------------------------------------------------

    # Local by default: text through Ollama, images through ComfyUI.
    ai_provider: AIProviderName = "ollama"
    ai_image_provider: ImageProviderName = "comfyui"

    # Optional override of the provider's default text model.
    ai_model: str | None = None

    ai_timeout_seconds: float = 300.0
    ai_max_retries: int = 1
    ai_max_output_tokens: int = 4096

    # Ollama (local text model)
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3:8b"
    ollama_num_ctx: int = 8192
    ollama_temperature: float = 0.5
    # How long Ollama keeps the model in memory after a request.
    ollama_keep_alive: str = "5m"
    # Qwen 3 "thinking" is slow and not needed for AMY's structured answers.
    ollama_think: bool | None = False
    ollama_json_repairs: int = 1

    # ComfyUI (local image model)
    comfyui_base_url: str = "http://127.0.0.1:8188"
    comfyui_checkpoint: str = "sdxl_lightning_4step.safetensors"
    # Workflow template name (file in app/ai/providers/comfyui/workflows or
    # COMFYUI_WORKFLOW_DIR): sdxl_lightning | sdxl_standard | your own.
    comfyui_workflow: str = "sdxl_lightning"
    comfyui_workflow_dir: Path | None = None
    comfyui_timeout_seconds: float = 300.0
    # "High quality" option: slower workflow + its checkpoint (must be installed in
    # ComfyUI; check the model licence before commercial use - see LOCAL_AI_SETUP.md).
    comfyui_quality_workflow: str = "sdxl_standard"
    comfyui_quality_checkpoint: str = "sd_xl_base_1.0.safetensors"
    # Image editing ("change X"): image-to-image template.
    comfyui_edit_workflow: str = "sdxl_img2img"
    # Override the template's steps / CFG (blank = template default).
    image_steps: int | None = None
    image_cfg: float | None = None
    # 1.0 = SDXL native sizes (~1 megapixel). Lower (e.g. 0.75) on small GPUs.
    image_resolution_scale: float = 1.0
    # Reject noise / black / blank images (broken GPU setup) and retry once.
    image_quality_check: bool = True

    # One GPU: unload one model before the other runs.
    gpu_sequential_loading: bool = True

    # Voice commands (H37): local speech-to-text with faster-whisper when it is
    # installed (pip install faster-whisper); otherwise the browser's speech API.
    voice_stt: Literal["auto", "off"] = "auto"
    voice_stt_model: str = "base"
    voice_stt_device: Literal["cpu", "cuda"] = "cpu"
    voice_stt_compute_type: str = "int8"
    voice_language: str | None = None

    # Claude (Anthropic) - optional hosted text provider, never a fallback.
    anthropic_api_key: str | None = None
    claude_model: str = "claude-opus-5-5"
    claude_effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"
    claude_refusal_fallback: bool = True

    # -----------------------------------------------------------------
    # Research engine (see app/research)
    # -----------------------------------------------------------------

    search_provider: SearchProviderName = "duckduckgo"
    searxng_url: str | None = None
    research_max_results: int = 6
    research_fetch_pages: int = 3
    research_page_chars: int = 4000
    # Render JavaScript-heavy pages with Playwright (requirements/research.txt).
    research_use_playwright: bool = False
    research_timeout_seconds: float = 15.0

    # -----------------------------------------------------------------
    # Posters
    # -----------------------------------------------------------------

    poster_default_layout: str = "bottom_band"
    poster_default_ratio: str = "1:1"
    poster_fonts_dir: Path | None = None

    # AWS Bedrock (planned - see app/ai/providers/bedrock.py)
    bedrock_region: str | None = None
    bedrock_model_id: str | None = None

    # -----------------------------------------------------------------
    # LinkedIn app (each workspace connects its own LinkedIn account)
    # -----------------------------------------------------------------

    linkedin_client_id: str | None = None
    linkedin_client_secret: str | None = None
    linkedin_redirect_uri: str = "http://127.0.0.1:8000/api/v1/linkedin/oauth/callback"
    linkedin_api_version: str = ""
    linkedin_scopes: str = "openid profile w_member_social"

    # -----------------------------------------------------------------
    # Runtime
    # -----------------------------------------------------------------

    storage_path: Path = BASE_DIR / "storage"

    log_level: str = "INFO"
    timezone: str = "UTC"

    wake_word_provider: str = "mock"
    stt_provider: str = "mock"
    tts_provider: str = "mock"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Require the X-AMY-Client header on state-changing requests
    # (CSRF defence that complements SameSite session cookies).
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
        "claude_model",
        "ollama_model",
        "ollama_base_url",
        "comfyui_base_url",
        "comfyui_checkpoint",
        "comfyui_workflow",
        "comfyui_quality_workflow",
        "comfyui_quality_checkpoint",
        "comfyui_edit_workflow",
        "voice_stt_model",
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
        "searxng_url",
        "comfyui_workflow_dir",
        "poster_fonts_dir",
        "image_steps",
        "image_cfg",
        "ollama_think",
        "bedrock_region",
        "bedrock_model_id",
        "linkedin_client_id",
        "linkedin_client_secret",
        "secret_key",
        "encryption_key",
        "google_client_id",
        "google_client_secret",
        "redis_url",
        "stripe_secret_key",
        "stripe_webhook_secret",
        "stripe_price_pro",
        "stripe_price_agency",
        "s3_bucket",
        "s3_region",
        "s3_endpoint_url",
        "smtp_host",
        "smtp_username",
        "smtp_password",
        "smtp_from",
        mode="before",
    )
    @classmethod
    def _blank_is_none(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("database_url", mode="before")
    @classmethod
    def _async_driver(cls, value):
        """Accept plain postgresql:// URLs and use the async psycopg driver."""

        if value is None or (isinstance(value, str) and not value.strip()):
            # ``DATABASE_URL=`` (as shipped in .env.example) means "use the default".
            return DEFAULT_DATABASE_URL
        if isinstance(value, str):
            value = value.strip()
            if value.startswith("postgres://"):
                value = "postgresql://" + value[len("postgres://"):]
            if value.startswith("postgresql://"):
                value = "postgresql+psycopg://" + value[len("postgresql://"):]
            if value.startswith("sqlite:///"):
                value = "sqlite+aiosqlite:///" + value[len("sqlite:///"):]
        return value

    @property
    def is_local_env(self) -> bool:
        return self.app_env.lower() in {"development", "dev", "local", "test"}

    @property
    def effective_secret_key(self) -> str:
        if self.secret_key:
            return self.secret_key
        if self.is_local_env:
            return DEV_SECRET_KEY
        raise RuntimeError(
            "SECRET_KEY must be set outside development."
        )

    @property
    def secure_cookies(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return not self.is_local_env

    @property
    def billing_enabled(self) -> bool:
        return bool(self.stripe_secret_key) and not self.mock_mode

    @property
    def google_login_enabled(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    def validate_for_runtime(self) -> None:
        """Refuse unsafe configuration outside local development."""

        if self.is_local_env:
            return
        if not self.secret_key or self.secret_key == DEV_SECRET_KEY:
            raise RuntimeError("SECRET_KEY must be set to a strong random value.")
        if len(self.secret_key) < 32:
            raise RuntimeError("SECRET_KEY must be at least 32 characters.")
        if self.database_url.startswith("sqlite"):
            raise RuntimeError("Use PostgreSQL (DATABASE_URL) outside development.")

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

        if self.ai_provider in {"mock", "ollama"}:
            return True  # local: availability is checked live (/models/status)
        if self.ai_provider == "claude":
            return bool(self.anthropic_api_key)
        return False


@lru_cache
def get_settings() -> Settings:
    settings = Settings()

    settings.storage_path.mkdir(
        parents=True,
        exist_ok=True,
    )

    return settings

# CLAUDE.md — AMY-backend

FastAPI backend for AMY. Python ≥ 3.12. Design: `../AMY-A&D/architecture/LLD/LLD.md`.

## Commands (run from `AMY-backend/`)

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements/dev.txt
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload   # /docs
.venv/bin/python -m pytest -q          # all tests (offline, mock mode forced by tests/conftest.py)
.venv/bin/ruff check app tests scripts seed.py alembic
.venv/bin/alembic upgrade head        # apply migrations (uses DATABASE_URL)
.venv/bin/python seed.py               # dev only: demo login demo@amy.local
```

Never run `scripts/database/reset_database.py` without the owner's explicit
approval (it drops every table; it also requires `--confirm-destroy-all-data`).

## Layout (`app/`)

| Package | Rule |
|---|---|
| `core/` | config, tenancy (context vars), security, exceptions, rate limit, redis, metrics |
| `db/` | SQLAlchemy models + async session; **schema changes need an Alembic revision** |
| `auth/` | passwords, sessions, roles/capabilities, account/workspace/invitation service |
| `billing/` | plans + Stripe |
| `api/dependencies.py` | `current_user`, `require("<capability>")` → `WorkspaceContext` (binds the tenant) |
| `api/v1/endpoints/` | thin handlers; every tenant endpoint depends on `require(...)` |
| `api/websocket.py` | `/ws?workspace=`; send events with `app.events.publish(...)` |
| `jobs/` | `enqueue(name, payload)`; handlers in `jobs/handlers.py`; worker in `jobs/worker.py` |
| `orchestrator/` | intent router, executor, task lifecycle (`TaskManager.start` enqueues) |
| `agents/<name>_agent/` | `agent.py` (mock + real), `schemas.py`, `prompts.py`; brand via `agents/brand.py` |
| `ai/` | **only place for AI vendor code** — see below |
| `integrations/` | LinkedIn (per-workspace connection), search, voice placeholders |
| `repositories/` | `get_store()` → `WorkspaceStore` (the only path to agent data) |
| `services/` | approval, publishing, usage, audit, e-mail, memory, planning, recurring tasks, notifications |
| `scheduler/` | schedule/cancel + `publish_due` (atomic claim) |
| `storage_backends/` | local / S3 files |

## Multi-tenant rules
* Never hardcode a company name or profile; use `agents/brand.py` / the workspace profile.
* Tenant data only through `get_store()` (needs a bound workspace) or queries filtered by `workspace_id`.
* New endpoint: `ctx: WorkspaceContext = Depends(require("<capability>"))`; record important actions with `audit_service.record(...)`.
* AI-consuming actions call `usage_service.consume(ws, AI_RUNS)` first.
* Add a tenant-isolation test for new data.

## AI layer contract

```python
from app.ai.manager import get_ai_manager
ai = get_ai_manager()
resp = await ai.generate_json(instructions=..., input_text=..., schema_name="x",
                              schema=STRICT_SCHEMA, use_web_search=False)
resp.data   # dict   (resp["data"] also works for old call sites)
resp.text   # str
await ai.generate_image(prompt=..., output_path=path,
                        options=ImageOptions(width=1024, height=1024))  # -> ImageResult(file_path, mime_type, width, height, seed)
```

* Provider by env: `AI_PROVIDER=ollama|claude|mock` (`bedrock` = planned, raises),
  `AI_IMAGE_PROVIDER=comfyui|mock`. Defaults: Ollama `qwen3:8b`, ComfyUI SDXL-Lightning.
  OpenAI/Gemini were removed (ADR-012) — don't re-add paid providers or fallbacks.
* GPU work runs under `get_gpu_manager().use("text"|"image")` (one job per process,
  the other model unloaded first). Workflows: `ai/providers/comfyui/workflows/*.json`.
* Source quality: `research/quality.annotate`; trend radar / competitor watch: `services/intelligence_service`
  (executor `_run_intelligence`); competitor pages only via `fetch_html` (SSRF-guarded).
* Brands: `tenancy.current_brand_id()`; `get_company_profile()` is brand-merged (`raw=True` for editing).
  Public approval links: `services/approval_link_service` (hashed secret, conditional claim).
* Other networks: `services/adapt_service` (rule based); resized posters via `image_service.poster_copy_png` (not stored).
* Standup: `services/standup_service.build` (pure). Voice: `integrations/voice/stt.py` (faster-whisper optional,
  `VOICE_STT*`); `/voice/transcribe` never logs or stores audio/text.
* Analytics: `services/analytics_service` uses only recorded `post.metrics` (no LinkedIn analytics API).
* Research: `app/research` (`get_research_engine().research(...)`); outbound URLs
  must pass `safety.ensure_public_url`; cite only sources in the bundle (`filter_cited_sources`).
* Posters: `services/image_service.create_poster` / `rerender_poster`,
  composer in `services/poster/` (Pillow + SVG). Model status: `services/model_status_service`.
* Real-model check (GPU machine): `python -m scripts.check_local_ai`;
  `AMY_LIVE_MODELS=1 pytest tests/live`. Normal tests use fake HTTP servers.
* New provider: subclass `AIProvider` in `ai/providers/`, add a builder to `TEXT_PROVIDERS`
  in `ai/factory.py`, add tests in `tests/unit/ai/`. No agent changes.
* Errors: raise/propagate `app.ai.exceptions.*` (incl. `AIModelUnavailableError`,
  `AIOutOfMemoryError`); messages give the user a fix, never URLs, prompts or keys.
* Never log prompts, model output or keys; log metadata only.
* Strict JSON schemas: `additionalProperties: false`, every property in `required`.

## Conventions
* Response envelope `{"success": true, "data": ...}`; errors via `AMYException` subclasses.
* Status strings UPPERCASE (`DRAFT`, `COMPLETED`); ids `str(uuid4())`; record times `time.time()`, DB columns timezone-aware datetimes.
* Match the existing vertical formatting in touched files; don't mass-reformat untouched modules.
* Background work: `app.jobs.enqueue(...)` (runs in-process or on the Redis worker); never bare `asyncio.create_task` for user work.
* State-changing endpoints are protected by `ClientHeaderMiddleware` automatically.

## Adding an agent
1. `agents/<x>_agent/{agent.py,schemas.py,prompts.py}` subclassing `BaseAgent`.
2. Register in `orchestrator/agent_manager.py`, `agents/agent_registry.py`,
   `TaskExecutor._build_plan`, and a `CommandRouter` pattern (+ router test).
3. Mock branch with deterministic output; real branch via `get_ai_manager()`.

## Known gaps
Live services unverified (real AI, LinkedIn OAuth, Google, Stripe, SMTP, S3);
no automatic retry for jobs lost by a crashed worker; NL schedule/publish
commands point users to the Posts page; placeholder modules in `tools/`, `security/`,
`schemas/<domain>.py`, some `services/*`. See `../AMY-A&D/development-plans/MIGRATION_PROGRESS.md`.

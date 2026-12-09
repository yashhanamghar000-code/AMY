# Backend Documentation

*Verified against `backend/` at commit `f44565d`. Endpoint details: `docs/API_REFERENCE.md`.*

## Bootstrap

`backend/app/main.py`
1. `get_settings()` (cached; creates `storage_path` directory) and `configure_logging(level)`
   (stdout, `asctime | level | name | message`).
2. `FastAPI(title="CTons AMY API", version="0.1.0")`.
3. `configure_cors(app)` — `CORSMiddleware`, origins from `CORS_ORIGINS`, credentials allowed,
   all methods/headers.
4. Exception handlers: `AMYException` → envelope with its status code; `Exception` → 500
   `INTERNAL_ERROR` (no details leaked).
5. Routers: health, agents, tasks, amy, research, competitors, keywords, content, creative,
   linkedin, calendar, analytics, memory, settings, voice — all with `prefix="/api"`; WS router
   at root (`/ws`).
6. `@app.on_event("startup")` (deprecated API, warns under current FastAPI) → `initialize_agents()`
   copies `AGENT_DEFINITIONS` into `store.agents`.

Run: `uvicorn app.main:app --host 127.0.0.1 --port 8000` from `backend/`.

## Configuration — `app/config.py`

`Settings(BaseSettings)`, env file = `<repo-root>/.env` (`PROJECT_ROOT / ".env"`), case-insensitive,
extra keys ignored. Key fields and defaults:

| Setting | Default | Used by |
|---|---|---|
| `mock_mode` | `True` | every agent, provider factories, `/linkedin/status` |
| `openai_api_key` | None | OpenAI providers (required in real mode) |
| `openai_model` / `openai_reasoning_model` / `openai_image_model` | `gpt-5.6` / `gpt-5.6` / `gpt-image-2` | client.py / (unused) / image.py |
| `linkedin_access_token`, `linkedin_author_urn`, `linkedin_api_version` | None/None/"" | LinkedIn provider + agent |
| `linkedin_client_id/secret/redirect_uri` | — | **unused** (no OAuth flow) |
| `database_url` | `postgresql+psycopg://amy:amy@localhost:5432/ctons_amy` | `database/session.py` (not on runtime path) |
| `storage_path` | `<repo-root>/storage` | creative agent output |
| `cors_origins` | localhost/127.0.0.1:5173 | CORS |
| `timezone`, `*_provider` (voice), `task_default_timeout_seconds`, `task_max_retries` | — | only echoed by `/api/settings`; not enforced |

Defects: `linkedin_api_version` declared twice (`config.py:29,47`); blank values in `.env.example`
(`OPENAI_MODEL=` etc.) override defaults with `""`; relative `STORAGE_PATH=storage` resolves
against the process CWD.

## Orchestration

- **`CommandRouter.classify`** (`orchestrator/router.py`) — lower-cases the command and tests regex
  groups in fixed order: SCHEDULE → LINKEDIN_PUBLISH → CREATIVE → CONTENT → COMPETITOR → KEYWORD
  → RESEARCH → `GENERAL`. Any message containing "schedule"/"publish" is captured first.
- **`TaskManager`** — stateless wrapper over `store` task CRUD; `cancel_task` only writes
  `CANCEL_REQUESTED`. Several instances exist (amy, tasks, content, creative routers) but share
  the singleton store.
- **`TaskExecutor.execute`** (`orchestrator/executor.py:143`)
  - `LINKEDIN_SCHEDULE` → raises `ValueError` **before** the try block → task stays `CREATED`,
    asyncio logs "Task exception was never retrieved".
  - plan = one agent per intent (`_build_plan`); empty plan (GENERAL) → task `COMPLETED` with
    "not implemented yet" message.
  - input mapping: default `{"topic": command}`; competitor adds two fixed competitor labels;
    creative uses **the latest post** in the store; linkedin passes `{"topic": command}` (agent
    requires `post_id` → always fails).
  - progress values are cosmetic (5/10/…/100); WS events `task.*` and `agent.*` broadcast.
  - `CancelledError` → `CANCELLED`; other exceptions → `FAILED` with `str(exc)`.
- **`AgentManager`** — maps names to classes (`AGENT_CLASSES`), tracks active agents per task;
  `cancel()` exists but nothing calls it.
- Unwired: `BasicPlanner`/`WorkflowEngine` (duplicate of `_build_plan`), `AGENT_PERMISSIONS`/
  `can_agent_use_tool`, `ExecutionContext`, `app/dependencies.py` getters.

## Agents (`app/agents/`)

All extend `BaseAgent` (`name`, `display_name`, `version`, `capabilities`, `status`,
`async run()`, `cancel()`, `health()`). Return dict: `agent, task_id, status, duration_ms, result`.

| Agent | Input | Mock behaviour | Real behaviour | Persists |
|---|---|---|---|---|
| `ResearchAgent` | `topic` | Fixed trends/findings; sources from mock search | Search via OpenAI web_search, then `generate_json(RESEARCH_SCHEMA, web_search)` | `store.add_research` (id = `time_ns`) |
| `CompetitorAgent` | `topic`, `competitors[]` | One fixed observation per competitor | search per competitor + `generate_json(COMPETITOR_SCHEMA)` | **nothing** |
| `KeywordAgent` | `topic` | Fixed keywords/hashtags (+ topic as primary) | `generate_json(KEYWORD_SCHEMA)` | **nothing** |
| `ContentAgent` | `topic` | **Identical post regardless of topic** | prompt = brand profile + top-5 memory hits + latest research | `store.add_post` (DRAFT) + memory `past_post` |
| `CreativeAgent` | `post_id` | Writes a fixed SVG to `storage/generated/images/<uuid>.svg` | concept via `generate_json`, image via Images API → PNG | `store.add_asset` |
| `LinkedInAgent` | `post_id` | `MockLinkedInProvider` returns `MOCK_POST_<hex>` | `RealLinkedInProvider.publish_text` | mutates post (`PUBLISHED`, `linkedin_post_id`), `add_publish_attempt` |
| Analytics | — | placeholder files | — | — |

Registry (`agent_registry.py`) marks `linkedin` and `analytics` `enabled: False`, but `enabled`
is never checked. Registry versions differ from class versions (e.g. linkedin 1.0.0 vs 4.0.0).

## Services

- `in_memory_store.py` — the data layer: tasks (dict), agents (dict), research/posts/memory/
  competitors/keywords/assets/scheduled_posts/publish_attempts/analytics (lists, linear scans),
  `linkedin_account`, hardcoded `company_profile`. No locking (single event loop), no eviction.
- `approval_service.py` — `submit_for_review` (DRAFT|REVIEW → REVIEW), `approve`
  (DRAFT|REVIEW → APPROVED; review step is optional), `reject` (any → DRAFT; **no route**).
  Errors are `ValueError`, mapped to **404** by routes even for state conflicts.
- `memory_service.py` — `save`, `search` (count of query words >2 chars contained in content),
  `delete` (no route), `list_all`.
- `agent_initializer.py` — startup registry copy.
- All other `*_service.py` — placeholders.

## Scheduler — `scheduler/service.py`

`schedule()` validates post (exists, `APPROVED`, unpublished), stores a schedule record, sets
**post status `SCHEDULED`**, and starts `asyncio.create_task(_wait_and_publish)` which sleeps
until the time and runs `LinkedInAgent` — which rejects non-`APPROVED` posts, so the schedule and
post always end `FAILED` (verified). `cancel()` cancels the asyncio task and marks the schedule
`CANCELLED` but leaves the post `SCHEDULED` (unpublishable). Jobs are lost on restart.
`jobs.py`, `registry.py`, `scheduler.py`, `timezone.py` are placeholders.

## Providers

- `providers/factory.py` — `get_openai_provider()` (new client each call), `get_search_provider()`
  (mock vs `OpenAIWebSearchProvider`).
- `providers/openai/client.py` — `OpenAIProvider.generate_text/generate_json` using
  `client.responses.create`, strict JSON schema, optional `{"type":"web_search"}` tool; wraps all
  errors in `OpenAIRequestError`. No retries/timeouts configured beyond SDK defaults.
- `providers/openai/image.py` — `images.generate(size="1024x1024")`, handles `b64_json` or URL.
- `providers/search/*` — `SearchProvider` ABC, mock, and OpenAI-backed search (`fetch` unused).
- `providers/linkedin/*` — ABC, mock, real (`/v2/userinfo`, `/rest/posts`, headers
  `Linkedin-Version`, `X-Restli-Protocol-Version: 2.0.0`), factory. Image publishing not
  implemented. `oauth.py`, `posts.py`, `media.py`, `exceptions.py` are placeholders.

## Middleware

`cors.py` (active), `error_handler.py` (active), `authentication.py` and `rate_limit.py`
(pass-through functions, **not registered**).

## Logging

`logging.basicConfig` to stdout. Agents `logger.exception` on failure. SQLAlchemy `echo=debug`
would log SQL if the DB layer were used. No secrets are logged by application code.

## Background processing

Bare `asyncio.create_task` without retaining references (amy, content, creative routes) —
tasks can in principle be garbage-collected mid-flight, exceptions surface only in logs, and
everything dies with the process. `TASK_DEFAULT_TIMEOUT_SECONDS`/`TASK_MAX_RETRIES` are unused.

## Database layer (not on the runtime path)

`database/session.py` (async engine, `get_db`), `database/base.py` (`Base`, `TimestampMixin`),
`init_db.py` (create_all + seed agents), `alembic/` (no versions). Currently broken — see
`docs/DATABASE_DOCUMENTATION.md`.

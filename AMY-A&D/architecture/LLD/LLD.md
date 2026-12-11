# AMY — Low-Level Design (LLD)

Status: branch `dev`, v0.3.0 multi-company (2026-12-10). Paths are relative to the repository root.
Companion: [HLD](../HLD/HLD.md)

## 1. Backend (`AMY-backend/app`)

### 1.1 Layers and dependency rule

```
api (v1 endpoints, websocket, dependencies)
  └─▶ orchestrator (router, executor, task_manager, agent_manager)
        └─▶ agents (research, competitor, keyword, content, creative, linkedin)
              ├─▶ ai           (manager → factory → providers)   ← vendor SDKs only here
              ├─▶ integrations (linkedin, search)
              └─▶ repositories (in_memory_store, company_profile)
services (approval, memory, scheduler) ─▶ repositories
core (config, security, exceptions, logging) ◀─ used by every layer
models/database  (SQLAlchemy; schema ready, not used at runtime yet)
```

Rule: a layer may depend only on layers below it and on `core`. Vendor SDKs
(`anthropic`, `openai`, `google.genai`) are imported **only** inside
`app/ai/providers/*`.

### 1.2 Package map

| Package | Responsibility | Key symbols |
|---|---|---|
| `core/config.py` | Typed settings; `validate_for_runtime()` (strong `SECRET_KEY`, no SQLite outside dev) | `Settings`, `get_settings()` |
| `core/tenancy.py` | Current workspace/user in context variables | `set_tenant`, `tenant()`, `current_workspace_id()` |
| `core/security.py` | CSRF header guard, WS origin check | `ClientHeaderMiddleware` |
| `core/rate_limit.py`, `core/redis.py`, `core/metrics.py` | Fixed-window limits, shared Redis client, Prometheus `/metrics` | `check`, `get_redis`, `install` |
| `core/exceptions.py` | Error hierarchy (`UsageLimitError` = 402) + JSON handlers | `AMYException` |
| `db/` | SQLAlchemy 2 async models, engine/session | `User`, `Workspace`, `Membership`, `Invitation`, `CompanyProfile`, `Record`, `LinkedInConnection`, `UsageCounter`, `AuditLog`, `session_scope` |
| `auth/` | Passwords (scrypt), JWT sessions, signed OAuth state, Fernet crypto, roles, account/workspace/invitation service | `service.*`, `roles.can` |
| `billing/` | Plans, Stripe checkout/portal/webhook | `PLANS`, `stripe_billing` |
| `api/dependencies.py` | `current_user`, `workspace_context`, `require(capability)`, rate-limit deps | `WorkspaceContext` |
| `api/v1/endpoints/*` | Thin handlers incl. `auth`, `workspaces`, `invitations`, `billing`, `assets` | — |
| `api/websocket.py` | `/ws?workspace=` — session + membership required, per-workspace fan-out | `ConnectionManager.send_to_workspace` |
| `events/` | Publish UI events (in-process or Redis pub/sub relay) | `publish`, `start_relay` |
| `jobs/` | Job registry, enqueue (in-process task or Redis list), cancel; `jobs/worker.py` consumer + scheduler loop | `enqueue`, `consume` |
| `orchestrator/` | Intent router, executor (`topic_from_command`), task lifecycle | `TaskExecutor.execute` |
| `agents/*` + `agents/brand.py` | Agents read the workspace's company profile via `brand` | `brand_block`, `render` |
| `repositories/workspace_store.py` | **Only** data path for agent data, bound to one workspace | `WorkspaceStore`, `get_store()` |
| `repositories/company_profile.py` | Profile fields, normalization, onboarding requirements | `normalize_profile`, `missing_onboarding_fields` |
| `integrations/linkedin/connections.py` | Per-workspace OAuth connection, encrypted tokens | `authorize_url`, `exchange_code`, `save_connection` |
| `services/` | approval, publishing, usage, audit, e-mail, memory | — |
| `scheduler/service.py` | Schedule/cancel; `publish_due` claims due posts atomically | `scheduler_service`, `publish_due` |
| `storage_backends/` | Local or S3 file storage for generated images | `get_storage` |

### 1.3 AI layer

```mermaid
classDiagram
  class AIProvider {
    <<abstract>>
    +name: str
    +supports_web_search: bool
    +generate_text(AIRequest) AIResponse
    +generate_json(AIJSONRequest) AIResponse
  }
  class ImageProvider {
    <<abstract>>
    +generate_image(prompt, output_path) ImageResult
  }
  class AIManager {
    -settings
    +provider (lazy)
    +image_provider (lazy)
    +generate_text(...)
    +generate_json(...)
    +generate_image(...)
    -_call(): timeout + retry transient
  }
  class AIResponse {
    text
    data
    response_id
    model
    input_tokens
    output_tokens
  }
  AIProvider <|-- ClaudeProvider
  AIProvider <|-- OpenAIProvider
  AIProvider <|-- GeminiProvider
  AIProvider <|-- BedrockProvider
  AIProvider <|-- MockAIProvider
  ImageProvider <|-- OpenAIImageProvider
  ImageProvider <|-- MockImageProvider
  AIManager --> AIProvider
  AIManager --> ImageProvider
  AIManager ..> AIResponse
```

* **Factory** (`ai/factory.py`): `TEXT_PROVIDERS` / `IMAGE_PROVIDERS` registries
  map config names to builders; providers are imported lazily so an unused
  SDK need not be installed (Gemini).
* **Manager** (`ai/manager.py`): one manager per process (`get_ai_manager()`),
  provider built on first use (a missing key only fails the feature that needs
  it). Outer wall-clock timeout = `AI_TIMEOUT_SECONDS × (AI_MAX_RETRIES+1)`;
  one extra retry with exponential backoff for `AITimeoutError`/`AIRateLimitError`
  on top of the SDK's own retries. Logs kind, latency and token counts only.
* **Claude provider** (`ai/providers/claude.py`): `AsyncAnthropic(timeout, max_retries)`,
  model `CLAUDE_MODEL` (default `claude-opus-5-5`), adaptive thinking (default),
  `output_config.effort=CLAUDE_EFFORT`, structured output via
  `output_config.format={"type":"json_schema","schema":…}`, web search tool
  `web_search_20260318`, streaming with `get_final_message()`, up to 3
  `pause_turn` continuations, `refusal`/`max_tokens` → `AIResponseError`,
  optional server-side refusal fallback (beta `server-side-fallback-2026-07-01`,
  `fallbacks="default"`, disable with `CLAUDE_REFUSAL_FALLBACK=false`).
  SDK errors map to `AITimeoutError`, `AIRateLimitError`, `AIConfigurationError`,
  `AIProviderError`.
* **OpenAI provider**: original Responses API logic (strict `json_schema`,
  `web_search` tool) behind the same interface; images via Images API.
* **Gemini provider**: `google-genai` (`client.aio.models.generate_content`,
  `response_json_schema`, `GoogleSearch` tool). Optional dependency
  (`requirements/gemini.txt`). Implemented, **not verified against the live API**.
* **Bedrock provider**: placeholder that raises "not available yet". **Not implemented.**
* **Mock provider**: builds schema-valid fake JSON; mock image writes an SVG.

Error codes returned to clients: `AI_NOT_CONFIGURED` (503), `AI_TIMEOUT` (504),
`AI_RATE_LIMITED` (429), `AI_BAD_RESPONSE` (502), `AI_PROVIDER_ERROR` (502).
Messages never contain the vendor name, prompts or keys (unit-tested).

### 1.4 Request pipeline

1. `MetricsMiddleware`, `CORSMiddleware` (allow-list `CORS_ORIGINS`).
2. `ClientHeaderMiddleware`: non-GET `/api*` without `X-AMY-Client` → `403 CLIENT_HEADER_REQUIRED`.
3. Dependencies: `current_user` (cookie `amy_session` or `Bearer`; checks
   `session_version`) → `workspace_context` (`X-AMY-Workspace`, or `?workspace=`
   on GET; defaults to the user's first workspace; membership required, else 403)
   → `require(capability)` (role check, else 403) → tenant bound for the request.
4. Optional rate limits (`limit_by_ip` on auth, `limit_commands` on agent runs) → 429.
5. Usage checks on AI runs, scheduled posts, members, owned workspaces → 402.
6. Exception handlers: `AMYException` → `{success:false,error}`; others → 500 generic.

`/ws?workspace=<id>`: allowed origin + valid session + membership, otherwise close 1008.

### 1.5 Task state machine

```mermaid
stateDiagram-v2
  [*] --> CREATED
  CREATED --> QUEUED: enqueued
  QUEUED --> RUNNING: worker starts plan
  QUEUED --> COMPLETED: GENERAL intent (no agent)
  QUEUED --> FAILED: NL schedule/publish (use the Posts page)
  RUNNING --> COMPLETED
  RUNNING --> FAILED: agent error
  QUEUED --> CANCELLED: cancel
  RUNNING --> CANCELLED: cancel (job.cancel())
  COMPLETED --> [*]
  FAILED --> [*]
  CANCELLED --> [*]
```

Cancel never modifies a task already in `COMPLETED|FAILED|CANCELLED`.

### 1.6 Post / schedule state machine

```mermaid
stateDiagram-v2
  [*] --> DRAFT
  DRAFT --> REVIEW: send for review (editor)
  DRAFT --> APPROVED: approve (admin)
  REVIEW --> APPROVED: approve (admin)
  REVIEW --> DRAFT: request changes / edit
  APPROVED --> DRAFT: request changes / edit
  APPROVED --> SCHEDULED: schedule (admin)
  SCHEDULED --> APPROVED: cancel
  SCHEDULED --> PUBLISHING: scheduler claims (once)
  APPROVED --> PUBLISHING: publish now
  PUBLISHING --> PUBLISHED
  PUBLISHING --> APPROVED: publish error (publish_error kept)
  PUBLISHED --> [*]
```

### 1.7 Configuration reference (backend)

See `AMY-backend/.env.example`. Groups: application (`APP_ENV`, `MOCK_MODE`,
`PUBLIC_APP_URL`), database (`DATABASE_URL`, `DB_AUTO_CREATE`), accounts
(`SECRET_KEY`, `ENCRYPTION_KEY`, `SESSION_TTL_HOURS`, `ALLOW_SIGNUP`, `GOOGLE_*`),
jobs (`QUEUE_BACKEND`, `REDIS_URL`, `WORKER_CONCURRENCY`, `SCHEDULER_POLL_SECONDS`),
rate limits, billing (`STRIPE_*`), storage (`STORAGE_BACKEND`, `S3_*`), e-mail
(`SMTP_*`), AI (`AI_PROVIDER`, …), LinkedIn app (`LINKEDIN_CLIENT_ID/SECRET`,
`LINKEDIN_REDIRECT_URI`). There is no global company profile or LinkedIn token any more.

### 1.8 Persistence

Tables (Alembic revision `0001`): `users`, `workspaces`, `memberships`
(unique workspace+user), `invitations` (token hash), `company_profiles` (JSON),
`records` (workspace_id, kind, status, due_at, JSON data), `linkedin_connections`
(one per workspace, encrypted tokens), `usage_counters` (workspace, metric,
period), `audit_logs`. JSONB on PostgreSQL, JSON on SQLite. The old pgvector
schema is archived in `AMY-A&D/legacy/pgvector-schema/`.

## 2. Frontend (`AMY-frontend/src`)

### 2.1 Structure

| Folder | Responsibility |
|---|---|
| `app/` | `App.tsx` (auth gating: login → create workspace → onboarding → pages), `router/` (History-API router), `routes/` table, `layouts/TopNav` (logo, Playground/Posts/Calendar/Settings, AMY's live status and current task, profile menu with company switcher and sign out). Route `fullScreen` lets the playground fill the window |
| `contexts/AuthContext.tsx` | Session, workspaces, selected workspace (localStorage), `can(capability)` |
| `contexts/CommandCenterContext.tsx` | Command flow, per-workspace WebSocket, `subscribeEvents(listener)` for raw task events |
| `features/auth/` | Login, sign-up, accept invitation |
| `features/onboarding/` | 3-step company profile wizard, create workspace |
| `features/playground/` | Home ("Pixel Playground"): `agentModel.ts` (pure reducer: real events + `GET /tasks` → AMY's mode), `AgentLiveContext`, `engine/` (canvas isometric renderer, sprite, character controller), floating panels (agent, activity, console, inspect) |
| `features/posts/` | Post list, editor (edit, review, approve, request changes, image, publish, schedule) |
| `features/calendar/` | Month grid, upcoming and history |
| `features/settings/` | Company profile, LinkedIn, team, plan & usage, audit log, my account |
| `services/api/` | `client.ts` + `auth`, `workspaces`, `content`, `linkedin`, `billing`, `amy`, `tasks` |

### 2.2 Visual design ("Pixel Playground" office)

The home page is a top-down pixel-art office drawn on one `<canvas>` (no extra
rendering library): back wall with windows, city skyline and a sky that follows
the viewer's real clock (day/dusk/night), wall clock, a tasks TV, a LinkedIn
publishing screen, wooden floor, lounge, kitchen, meeting corner, a kanban
board and an inbox printer.

**People = real agents.** AMY (orchestrator, "lead") has her own desk; each
backend agent module (`research`, `competitor`, `keyword`, `content`,
`creative` → "Image Agent", `linkedin`) and the post scheduler has one pixel
person at its own desk (`features/playground/team.ts`). No character exists
without a backend counterpart.

State flow (all real):
* AMY: `agentModel.ts` → `deriveView` → idle (seated), thinking (walks to the
  board, "?"), working (walks to stand by the agent whose `agent.started` step
  is running), completed (✓), error (!).
* Specialists: `team.ts` → `agent.started/progress/completed` for that agent
  id, `task.failed`/`task.cancelled` for the task it was running; the scheduler
  reacts to `post.scheduled/unscheduled/publish_failed`, the LinkedIn agent to
  `post.published`. Working = typing with a live monitor and progress bar;
  done = stands up with ✓ (3.5 s, then sits); error = hands on head until the
  next step or "Clear". A seated idle person dozes ("zZ") after 60 s without
  any activity.
* A task known only from `GET /tasks` (page opened mid-run) is shown on the
  agent its intent maps to (`INTENT_TO_AGENT`).
* `CharacterController` paths around the furniture on a grid (BFS) and adds a
  minimum on-screen time per state; it never invents a state.

Panels are DOM overlays: left column (team roster + activity feed), command
console, camera controls, inspect panel (any person, desk, board, printer,
screen, event or task; bottom sheet on phones). Name tags follow characters
and scale with zoom. The camera fits the office into the space the panels
leave free (narrow screens frame the desk area). The render loop stops while
the tab is hidden, honours reduced motion and caps the pixel ratio at 2.

### 2.3 API client contract

`apiRequest<T>(path, {method, body, signal, timeoutMs, workspaceId})`:
* Sends `X-AMY-Client`, the selected workspace as `X-AMY-Workspace`, and the
  session cookie (`credentials: same-origin`).
* A 401 outside `/auth/*` signs the UI out (session expired).
* Errors are normalized into `ApiError{status,code,message,details}`.

### 2.4 Command flow in the UI

As before (reducer + `useTaskTracker` polling, refreshed by WebSocket events);
the socket URL carries `?workspace=` and the provider is re-created when the
company changes.

## 3. Deployment units

| Unit | Image | Port | User | Health |
|---|---|---|---|---|
| backend | `python:3.12-slim` multi-stage | 8000 (internal) | `amy` uid 10001 | `GET /api/v1/health` |
| frontend | `nginx-unprivileged:1.27-alpine` | 8080 | `nginx` uid 101 | `GET /healthz` |
| worker | same backend image, `python -m app.worker` | — | `amy` uid 10001 | process |
| postgres | `postgres:17` | 5432 (internal) | postgres | `pg_isready` |
| redis | `redis:7-alpine` | 6379 (internal) | redis | `redis-cli ping` |

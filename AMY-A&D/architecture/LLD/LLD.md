# AMY — Low-Level Design (LLD)

Status: branch `dev`, 2026-12-09. Paths are relative to the repository root.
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
| `core/config.py` | Typed settings from env/.env; blank-value handling | `Settings`, `get_settings()`, `ai_configured` |
| `core/security.py` | CSRF-style header guard, WS origin check | `ClientHeaderMiddleware`, `is_allowed_websocket_origin` |
| `core/exceptions.py` | Error hierarchy + JSON handlers | `AMYException`, `ProviderError`, handlers |
| `core/logging.py` | Log format/level | `configure_logging` |
| `api/v1/router.py` | Aggregates endpoint routers | `api_router` |
| `api/v1/endpoints/*` | HTTP handlers (thin) | 15 routers |
| `api/websocket.py` | `/ws` event bus | `ConnectionManager`, `manager` |
| `orchestrator/router.py` | Regex intent classifier | `CommandRouter.classify` |
| `orchestrator/executor.py` | Intent → agent plan → run → task updates/events | `TaskExecutor.execute` |
| `orchestrator/task_manager.py` | Task CRUD + job registry + cancel | `TaskManager.register_job/cancel_task` |
| `agents/*` | Domain work; mock and real branches | `BaseAgent.run` |
| `ai/*` | Provider-independent AI | see 1.3 |
| `integrations/search` | Web search abstraction | `SearchProvider`, `MockSearchProvider`, `AIWebSearchProvider`, `get_search_provider` |
| `integrations/linkedin` | LinkedIn client + mock | `get_linkedin_provider` |
| `repositories/in_memory_store.py` | All runtime data | `InMemoryStore`, `store` |
| `repositories/company_profile.py` | Brand profile loader | `load_company_profile` |
| `services/*` | Approval transitions, memory search | `approval_service`, `memory_service` |
| `scheduler/service.py` | One-shot timed publishing | `SchedulerService.schedule/cancel` |
| `models/*`, `database/*` | SQLAlchemy schema, session, init/seed | `Agent`, …, `initialize_database` |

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

1. `CORSMiddleware` (allow-list `CORS_ORIGINS`).
2. `ClientHeaderMiddleware`: for `/api*` non-GET/HEAD/OPTIONS requests, missing
   `X-AMY-Client` → `403 CLIENT_HEADER_REQUIRED` (toggle `REQUIRE_CLIENT_HEADER`).
3. Router `/api/v1/...` (schema) and `/api/...` (legacy alias, hidden).
4. Exception handlers: `AMYException` → `{success:false,error}`; others → 500 generic.

`/ws`: rejected with close code 1008 when a browser `Origin` is not in `CORS_ORIGINS`.

### 1.5 Task state machine

```mermaid
stateDiagram-v2
  [*] --> CREATED
  CREATED --> RUNNING: executor starts plan
  CREATED --> COMPLETED: GENERAL intent (no agent)
  CREATED --> FAILED: NL schedule (use calendar API)
  RUNNING --> COMPLETED
  RUNNING --> FAILED: agent error
  CREATED --> CANCELLED: cancel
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
  DRAFT --> REVIEW: POST /content/{id}/review
  REVIEW --> APPROVED: POST /content/{id}/approve
  APPROVED --> SCHEDULED: POST /calendar/schedule
  SCHEDULED --> APPROVED: due time (internal) / cancel
  APPROVED --> PUBLISHED: LinkedIn agent
  APPROVED --> FAILED: publish error
  PUBLISHED --> [*]
```

### 1.7 Configuration reference (backend)

See `AMY-backend/.env.example`. Groups: application (`APP_ENV`, `MOCK_MODE`,
`DEBUG`), AI (`AI_PROVIDER`, `AI_IMAGE_PROVIDER`, `AI_MODEL`,
`AI_TIMEOUT_SECONDS`, `AI_MAX_RETRIES`, `AI_MAX_OUTPUT_TOKENS`,
`ANTHROPIC_API_KEY`, `CLAUDE_*`, `OPENAI_*`, `GEMINI_*`, `BEDROCK_*`),
LinkedIn, runtime (`STORAGE_PATH`, `COMPANY_PROFILE_PATH`, `CORS_ORIGINS`,
`REQUIRE_CLIENT_HEADER`). `.env` is read from the repo root and then
`AMY-backend/.env` (later wins); environment variables override both.

### 1.8 Persistence plan

`InMemoryStore` is the only runtime store. `repositories.get_store()` is the
seam: a `PostgresStore` implementing the same methods (tasks, posts, research,
memory, assets, schedules) will replace it, using the existing SQLAlchemy
models (`app/models`, 24 tables, verified creatable) and Alembic migrations.

## 2. Frontend (`AMY-frontend/src`)

### 2.1 Structure

| Folder | Responsibility |
|---|---|
| `app/` | `App.tsx` composition root; `routes/` route table; `providers/` global providers; `layouts/AppShell` |
| `features/command-center/` | Page + components (`TopBar`, `AgentSidebar`, `AgentWorld`, `ActivityFeed`, `ChatPanel`, `BottomBar`) |
| `contexts/CommandCenterContext.tsx` | Wires store, API, WebSocket, voice; exposes `useCommandCenter()` |
| `store/commandCenterStore.ts` | Pure reducer + actions (unit-tested) |
| `services/api/` | `client.ts` (single HTTP entry point), `errors.ts`, typed endpoint modules |
| `services/integrations/eventSocket.ts` | `/ws` client with exponential-backoff reconnect |
| `hooks/` | `useTaskTracker` (poll until terminal, refreshed by WS events), `useSpeechRecognition` |
| `config/env.ts` | `VITE_*` runtime config (public values only) |
| `constants/`, `types/`, `utils/` | Static UI data, API contracts, helpers |
| `components/common|ui` | Shared components (`ErrorBoundary`, `StatusDot`) |
| `tests/` | Vitest + Testing Library |

### 2.2 API client contract

`apiRequest<T>(path, {method, body, signal, timeoutMs})`:
* URL = `VITE_API_BASE_URL` (default `/api/v1`) + path.
* Always sends `Accept: application/json` and `X-AMY-Client: amy-frontend`.
* Timeout via `AbortController` (`VITE_REQUEST_TIMEOUT_MS`, default 30 s).
* Returns `data` of `{success:true,data}`; throws `ApiError{status,code,message,details}` for
  `{success:false,error}`, FastAPI `{detail}`, invalid JSON, timeouts (`TIMEOUT`)
  and network failures (`NETWORK_ERROR`, status 0).

### 2.3 Command flow in the UI

1. `runCommand(text)` → reducer `command/sent` (instant local agent guess).
2. `sendCommand` → `command/accepted` with backend intent; `GENERAL` shows no agent.
3. `useTaskTracker` polls `GET /tasks/{id}` (default every 2 s); every WS event
   with a `task_id` triggers an immediate re-check.
4. Terminal status → `task/finished` → `COMPLETED` or `ERROR` with the backend's error text.

## 3. Deployment units

| Unit | Image | Port | User | Health |
|---|---|---|---|---|
| backend | `python:3.12-slim` multi-stage | 8000 (internal) | `amy` uid 10001 | `GET /api/v1/health` |
| frontend | `nginx-unprivileged:1.27-alpine` | 8080 | `nginx` uid 101 | `GET /healthz` |
| postgres | `pgvector/pgvector:pg17` | 5432 (internal) | postgres | `pg_isready` |

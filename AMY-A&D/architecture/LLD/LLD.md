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
(`anthropic`; HTTP clients for Ollama/ComfyUI) are used **only** inside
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
    +generate_image(prompt, output_path, ImageOptions) ImageResult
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
  AIProvider <|-- OllamaProvider
  AIProvider <|-- ClaudeProvider
  AIProvider <|-- BedrockProvider
  AIProvider <|-- MockAIProvider
  ImageProvider <|-- ComfyUIImageProvider
  ImageProvider <|-- MockImageProvider
  OllamaProvider ..> GPUManager
  ComfyUIImageProvider ..> GPUManager
  AIManager --> AIProvider
  AIManager --> ImageProvider
  AIManager ..> AIResponse
```

Default since the local-AI migration ([ADR-012](../architecture-decisions/ADR-012-local-ai-models.md)):
text = **Ollama** (Qwen 3 8B), images = **ComfyUI** (SDXL-Lightning). No paid
provider is ever used as a fallback.

* **Factory** (`ai/factory.py`): `TEXT_PROVIDERS` = `ollama`, `claude`, `bedrock`,
  `mock`; `IMAGE_PROVIDERS` = `comfyui`, `mock`. Providers are imported lazily.
  OpenAI and Gemini were removed (config rejects them).
* **Manager** (`ai/manager.py`): one manager per process (`get_ai_manager()`),
  provider built on first use. Outer wall-clock timeout covers retries and
  JSON repair rounds; images get `COMFYUI_TIMEOUT_SECONDS × 2 + 30`. Logs kind,
  latency and token counts only.
* **Prompt manager** (`ai/prompt_manager.py`): system prompts for JSON/text,
  a strict-subset JSON-schema validator, tolerant JSON extraction (code fences),
  repair prompt listing the validation errors.
* **Ollama provider** (`ai/providers/ollama/`): `OllamaClient` (`/api/chat` with
  `format=<schema>`, `options.num_ctx/temperature/num_predict`, `keep_alive`,
  `think`; `/api/tags`, `/api/ps`, unload via `/api/generate keep_alive=0`).
  JSON answers are validated; on failure up to `OLLAMA_JSON_REPAIRS` repair
  rounds. `done_reason=length` → `AIResponseError`. Errors: connection →
  `AIModelUnavailableError` ("not running"), 404/"not found" → "not installed",
  CUDA OOM → `AIOutOfMemoryError`; a model that rejects `think` is retried without it.
  `supports_web_search=False`: research material comes from `app/research`.
* **ComfyUI provider** (`ai/providers/comfyui/`): `ComfyUIClient` (`POST /prompt`,
  poll `GET /history/{id}`, `GET /view`, `POST /free`, `/system_stats`,
  `/object_info/CheckpointLoaderSimple`). `ImageWorkflowManager` loads JSON
  templates (`workflows/sdxl_lightning.json`, `sdxl_standard.json`, optional
  `COMFYUI_WORKFLOW_DIR`) of the form `{meta: {bindings, output_node, …}, workflow}`;
  bindings put checkpoint, prompts, size, seed, steps, cfg into node inputs.
  Sizes snap to multiples of 64 (512–1536) × `IMAGE_RESOLUTION_SCALE`. On OOM:
  `/free`, retry once at 75 %.
* **GPU manager** (`ai/gpu_manager.py`): `use("text"|"image")` async context —
  one GPU workload per process; when the kind changes and
  `GPU_SEQUENTIAL_LOADING` is on, the other model is released first. `state()`
  feeds the model status API; `query_gpu_memory()` reads `nvidia-smi`.
* **LLM manager** (`ai/llm_manager.py`): installed/loaded state and VRAM of the
  content model for `/models/status`.
* **Claude provider** (`ai/providers/claude.py`): optional hosted alternative
  (`AI_PROVIDER=claude` + key), unchanged: adaptive thinking, structured output,
  web search tool, streaming, refusal fallback.
* **Bedrock provider**: placeholder that raises "not available yet". **Not implemented.**
* **Mock provider**: schema-valid fake JSON; mock image draws a deterministic PNG gradient.

#### Research engine (`app/research/`)

`ResearchEngine.research(topic, context, sites)` → `ResearchBundle`: up to two
search queries (`DuckDuckGoSearch` HTML endpoint or `SearxngSearch`), dedupe,
fetch the top `RESEARCH_FETCH_PAGES` pages (concurrency 3) and any given/company
URLs, extract title/description/main text/date with BeautifulSoup (optional
Playwright for JS pages). `safety.ensure_public_url` resolves the host and
refuses non-global addresses; redirects are followed manually and re-checked;
responses capped at 2 MB, HTML only. `as_context()` numbers sources `[n]` for the
prompt; `filter_cited_sources` drops any URL the model cites that the engine did
not fetch (no invented sources).

#### Posters (`app/services/poster/`, `image_service.py`)

Copy (`content_service.poster_copy`: headline, subtitle, CTA, image brief, JSON)
→ `image_prompt_builder` (brief + style + layout composition hints + brand
colours, negative prompt) → image at the SDXL size for the ratio
(`GENERATION_SIZES`) → `poster_composer`: a plan of draw ops rendered by Pillow
(PNG, JPEG) and as SVG (background embedded), layouts `bottom_band`,
`left_panel`, `centered`, `top_banner`, ratios 1:1, 4:5, 1.91:1, 16:9, 9:16,
Poppins fonts (OFL), text colour by contrast, auto-fit. Stored as a `poster`
asset with `formats{png,jpg,svg}` and `background_asset_id`; re-render
(`POST /creative/posters/{id}/render`) reuses the background (CPU only).

The image brief is one concrete scene (subject, action, setting, light, camera);
`clean_brief` removes quoted words and requests for text/logos/charts before
SDXL sees it, and the negative prompt excludes typography and signage.
The picture follows the post's **topic** (`post.topic`, sent to the model as
`TOPIC:`): a brief that does not mention the topic's subject words
(`topic_subject` drops "coming soon", "launch", "write a post about" …) is
replaced by `concrete_scene(subject)` (abstract themes such as CO2/carbon, AI,
security, data map to a drawable scene; otherwise "realistic photo of
<subject>"), and the mock brief is built the same way. The brand's general
`visual_style` is not added to the SDXL prompt (it pulled pictures to the industry).
The Create page shows the brief used ("Picture asked for") from the asset's `concept`.
`python -m scripts.check_local_ai --topic "<topic>"` runs the real pipeline and prints each step. Users can
write the picture themselves (`image_brief`, max 600, on campaign and poster
requests; used as given). Brand colours reach SDXL as colour names
(`colour_name`), never hex codes.
Every ComfyUI image passes `app/ai/image_quality.assess` (neighbour-pixel
correlation at two scales, mean and contrast): noise, black or flat frames
are retried once with a new seed, then `AIBadImageError` is raised. While the
sampler runs, ComfyUI websocket `progress` messages become
`ImageOptions.progress(step, total)` → `agent.progress` "step x of y" events
(best effort; no websocket = no steps, image still produced).
`GET /assets/{id}` returns editor details (no storage keys/prompts); the
frontend opens a post's poster with `/create?post=<id>`.

Templates (`layouts.TEMPLATES`: quote, stat, chart, event, hiring, launch) set
layout, style, background and badge defaults (`PosterOptions.normalized`).
Extra poster fields: `badge`, `source`, `chart` (≤ 6 bars), `chart_unit`; a
chart or key number without a source is credited "your data". Backgrounds:
`ai` (SDXL), `brand` (gradient drawn from the brand colours, no GPU, no model
call when the headline is given) or `photo` (`save_photo`: validated,
re-encoded JPEG, asset type `photo`). Research stores the page text it read
(`evidence`, ≤ 8 × 4000 chars); `poster/figures.find_figures` returns only
numbers that occur in that text, with their sentence and URL. `quality: high`
runs `COMFYUI_QUALITY_WORKFLOW` with `COMFYUI_QUALITY_CHECKPOINT` and that
template's own sampler settings. `edit_poster` (img2img) uploads the current
background to ComfyUI (`/upload/image`), runs `COMFYUI_EDIT_WORKFLOW` with the
fast workflow's sampler and `denoise` = strength, stores the new background
(`edited_from`) and recomposes the same texts. There are no masks: the whole
picture changes.

#### Writing tools (`services/writing_service.py`)

Per post: tone rewrite, 3 variations, 5 hooks, carousel slide text (strict JSON
schemas, deterministic mock branch); results are suggestions the editor applies
and the user saves. Hashtag scoring is rule-based (post text, preferred tags,
pillars, broad/long/invalid tags) and says it uses no reach data. Carousel:
`services/poster/carousel.py` renders 1080×1350 branded pages → PNG pages +
one PDF (`asset_type: carousel`, `page_keys`). Repurpose: `fetch_html` (SSRF
guard on every hop) + `extract` → N drafts saved as `DRAFT` posts with
`sources_used`. Voice learning: measured stats + model description; example
phrases are kept only if they occur in the samples; saved into
`brand_voice` / `voice_examples` (used by `brand_block`) only by the user.

#### Campaign task

`POST /creative/campaigns` → task type `CAMPAIGN`, plan `research → content →
creative`; each step gets the previous result (research id, post id). Progress
is published as `agent.progress` events (WebSocket) with human-readable steps.
`GET /models/status` returns availability for everyone and model names / GPU
memory for `manage_models` (admin); never URLs or paths.

#### Planning (Group D)

* **Autopilot** (`POST /calendar/autopilot`, or a chat command matching
  `CommandRouter.PLAN_PATTERNS` → `CONTENT_PLAN`): `planning_service.plan_slots`
  (dates in the given IANA zone from tomorrow, stored UTC) → `rotate_pillars`
  (least used, then longest unused, round robin) → `plan_topics` (strict JSON;
  mock: pillar + rotating angle) → for each slot the executor runs the real
  `content` agent (`use_research: false`, so unrelated research is not cited)
  and optionally `creative` (brand or AI background), sets `pillar`,
  `planned_at`, `plan_task_id` and moves the post DRAFT → REVIEW. Nothing is
  scheduled or published. One `plan.ready` notification (approvers, e-mail).
  Usage: the endpoint charges one AI run per post up front (`prepaid`); a chat or
  recurring plan charges 1 at start and the rest in the executor.
* **Best times**: only posts with `metrics` typed in by the team
  (`POST /content/{id}/metrics`, PUBLISHED only). Fewer than 5 → `basis:
  general` with a note that says it is not measured; ≥ 5 → average of
  reactions + comments + reposts per weekday and time block in the viewer's zone.
* **Recurring tasks**: `recurring` records (`ACTIVE|PAUSED`), `due_at` mirrors
  `next_run_at` (`DUE_FIELDS`). `scheduler_loop` → `recurring_service.run_due` →
  `claim_due_recurring` moves `due_at` to the next run with a conditional
  UPDATE on the old `due_at` (one worker per run), then starts a normal task
  under `tenant(workspace, created_by)`. Validation refuses `LINKEDIN_PUBLISH` /
  `LINKEDIN_SCHEDULE` and unknown commands. Failures set `last_error` and notify.
* **Notifications**: `notification` records with `audience` (`approvers` =
  roles with `approve_posts`, or `all`) and per-user `read_by`; pushed as
  `notification.created` on the WebSocket. Created on review, approve, request
  changes, scheduled publish failure, plan ready, recurring failure. E-mail
  (`NOTIFICATION_EMAILS`, needs SMTP) only to approvers, title + link, no post text.

#### Research & intelligence (Group E)

* **Source quality** (`app/research/quality.py`): rule-based score 0–100 per source
  (publication date, how much page text was read, https, official/academic domain,
  competitor's own site, demo data capped at 30) → `quality {score, label, reasons}`.
  Added by the research agent and when a stored report is read. No model involved.
* **Research library**: research records gain `saved` / `title`; `GET /research`
  lists summaries (count of posts with `research_id`); `POST /content/generate
  {research_id}` reuses the stored report (the content agent links the post).
* **Trend radar** (`TREND_SCAN`, also recurring and chat): `intelligence_service.scan_trends`
  runs up to 3 searches (industry news + 2 pillars), dedupes, scores, keeps 12;
  ideas (strict JSON) must point to a found item, otherwise dropped. Stored as
  `trend_scan` records; `trend.ready` notification.
* **Competitor watch** (`COMPETITOR_WATCH`): `watch` records (max 10, public URL via
  `ensure_public_url`). A check fetches the page (`fetch_html`, SSRF-guarded),
  extracts same-site headline links and compares them with the saved snapshot:
  the first check is a baseline, later checks report only new links. The summary
  uses only those headlines. Stored as `competitor_report`; `competitors.ready`.
  Mock mode uses example.com demo links (one new per check).

#### Analytics (Group F)

* Source of truth: `post.metrics` typed in by the team (`POST /content/{id}/metrics`,
  PUBLISHED posts). LinkedIn's analytics API is **not** used: it needs LinkedIn app
  review and organisation/member analytics scopes that AMY does not have.
* `services/analytics_service.py` (pure functions, no model): `overview` (totals,
  engagement rate only over posts with impressions, 12 weekly buckets in the viewer's
  zone), `insights` (needs ≥ 5 measured posts; groups need ≥ 2 posts; a finding only
  when the best comparable group is ≥ 20 % above the average; always labelled as a
  hint), `experiment_result` (two-proportion z-test when both have impressions,
  |z| ≥ 1.96 → winner; otherwise ≥ 1.5× and ≥ 5 more engagements → "leaning",
  explicitly indicative).
* `experiment` records `{name, post_a, post_b}` (max 20). Content posts now store
  `tone`, used as one of the insight dimensions.

#### Team & business (Group G)

* **Brands**: `brand` records `{name, profile}` (only filled-in, cleaned profile
  fields). `core.tenancy` has a third context var `brand_id`; `workspace_context`
  binds it from `X-AMY-Brand` after checking the brand exists in the workspace.
  It travels in job payloads (`jobs.enqueue` / `run_job`), on tasks (`brand_id`),
  on recurring rules and on posts. `WorkspaceStore.get_company_profile()` merges
  the brand over the workspace profile; `raw=True` (profile editing) does not.
* **Comments**: `comment` records `{post_id, author_id, author_name, source, text,
  resolved}`; deleted with their post.
* **Client approval links**: `approval_link` records (status `OPEN → DECIDED |
  REVOKED`, `secret_hash`, `expires_at`). Public routes resolve the token with
  `find_record_any_workspace` + constant-time hash check, then run under
  `tenant(workspace)`. The decision claims the link with `expected_status={"OPEN"}`
  (row lock) before calling `approval_service.approve/reject`; the client's comment
  is stored as a `source: client` comment; approvers are notified (+ e-mail).
* **Usage**: `usage_service.record` (no limit, never raises) counts `images`
  (generated poster / carousel / background assets) and `gpu_text_ms` /
  `gpu_image_ms` (time a job held the GPU in `GPUManager.use`, not the wait).
  `usage_service.monthly` adds posts per month from `records.created_at`.

#### Playground extras (Group H)

* **Standup**: `services/standup_service.build(...)` is pure (records in, dict out;
  unit-tested with a fixed clock). The endpoint reads tasks (newest 200), posts,
  schedules, trend scans, watches and reports; "today" uses the viewer's time zone.
  Suggestions are rule-based (failed tasks, review queue, approved-not-scheduled,
  empty next 7 days, stale trend scan, competitors not checked, results missing).
* **Voice**: `integrations/voice/stt.py` loads faster-whisper lazily (`VOICE_STT*`
  settings), one transcription at a time, in a thread, under `GPUManager.use("text")`
  only on CUDA. Audio goes to a temp dir that is deleted after use; only the text
  length is audited. The frontend `useVoiceInput` asks `/voice/status` once and
  records with `MediaRecorder` (≤ `max_seconds`) or uses the browser's speech API.
* **Bubbles / confetti**: bubbles show `workerActivity` (the agent's own progress
  message); `Celebration` reacts only to a new `postSignal` with `ok` (real
  `post.published`), skips the pieces for reduced motion.

#### Platform (Group I)

* **Other networks**: `services/adapt_service.adapt(post, profile)` is pure and rule
  based (no AI): Instagram 2,200 chars, ≤ 5 hashtags, links → "link in bio";
  X 280 with links weighted 23, split into a numbered thread by sentence/word;
  Facebook ≤ 3 hashtags. The poster endpoint binds the **post's** brand (a download
  link cannot send `X-AMY-Brand`) and renders with `image_service.poster_copy_png`
  (same background and copy, another ratio, returned as bytes, never stored).
* **Mobile approve**: ≤ 900 px the post opens below the list and the page scrolls to
  it ("← All posts" returns); ≤ 640 px the action row is sticky and one line high.
* **GPU hosting**: `AMY-Deployment/environments/gpu/docker-compose.gpu.yml` adds
  `ollama`, `ollama-pull`, `comfyui-models`, `comfyui` (no published ports) and
  points backend/worker at them; frontend bound to 127.0.0.1 behind a TLS proxy.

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
(`SMTP_*`), AI (`AI_PROVIDER`, `AI_IMAGE_PROVIDER`, `OLLAMA_*`, `COMFYUI_*`,
`IMAGE_*`, `GPU_SEQUENTIAL_LOADING`), research (`SEARCH_PROVIDER`, `SEARXNG_URL`,
`RESEARCH_*`), posters (`POSTER_*`), LinkedIn app (`LINKEDIN_CLIENT_ID/SECRET`,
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

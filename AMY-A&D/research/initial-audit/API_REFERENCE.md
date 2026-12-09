# API Reference

*Discovered from `backend/app/api/routes/*.py` and `/openapi.json` (commit `f44565d`).
Base URL (local): `http://127.0.0.1:8000`. Interactive docs: `/docs`.*

## Conventions

- **Authentication / authorization: none** on every endpoint and on `/ws`.
- Success envelope: `{"success": true, "data": <payload>}`.
- Error shapes (three coexist):
  - `HTTPException` → `{"detail": "<message>"}` (most 400/404s).
  - Pydantic validation → `422 {"detail": [ {type, loc, msg, input} ]}`.
  - Unhandled exception → `500 {"success": false, "error": {"code": "INTERNAL_ERROR", "message": "An unexpected server error occurred.", "details": {}}}`.
  - `/api/amy/command` empty message → **HTTP 200** `{"success": false, "error": {"code": "EMPTY_COMMAND", ...}}`.
- Most POST bodies are untyped `payload: dict` — fields are read with `payload.get()`; unknown
  fields are ignored; body must be JSON with `Content-Type: application/json` (else 422).
- All data is in-memory; IDs are UUID strings (research IDs are nanosecond timestamps).

## Endpoint inventory

| Method | Path | Purpose | Body / params | Success data | Errors | Code |
|---|---|---|---|---|---|---|
| GET | `/` | App info | — | `{application, status:"online", version, storage:"in_memory", docs}` | — | `main.py:167` |
| GET | `/api/health` | Health | — | `{status:"healthy", services:{database, openai:"configured"\|"mock", linkedin, voice, scheduler}, storage, mock_mode}` (services mostly hardcoded `disabled_for_now`) | — | `health.py` |
| GET | `/api/settings` | Non-secret settings | — | `{app_name, app_env, mock_mode, timezone, wake_word_provider, stt_provider, tts_provider}` | — | `settings.py` |
| GET | `/api/agents` | Agent registry | — | list of `{name, display_name, description, version, status, enabled, capabilities}` (7) | — | `agents.py` |
| POST | `/api/amy/command` | **Main entry**: classify + run in background | `{message: str}` | `{task_id, intent, status:"QUEUED", message}` | 200 `success:false EMPTY_COMMAND`; 422 non-JSON | `amy.py:22` |
| POST | `/api/tasks` | Create a task record (does **not** execute) | `TaskCreate {command (1–5000), task_type="GENERAL", priority="normal", company_id?, created_by?}` | task dict | 422 | `tasks.py:16` |
| GET | `/api/tasks` | List tasks | — | list of task dicts | — | `tasks.py:32` |
| GET | `/api/tasks/{task_id}` | Get task | path | task `{id, command, task_type, status, progress, priority, result, error}` | 404 `{detail}` | `tasks.py:41` |
| POST | `/api/tasks/{task_id}/cancel` | Flag cancel | path | task with `status:"CANCEL_REQUESTED"` (no state check, does not stop work) | 404 | `tasks.py:60` |
| GET | `/api/research` | List research reports | — | list `{id, task_id, topic, result:ResearchResult, created_at, duration_ms}` | — | `research.py:12` |
| GET | `/api/research/{research_id}` | Get report | path | report | 404 | `research.py:25` |
| GET | `/api/competitors` | List competitors | — | **always `[]`** (hardcoded) | — | `competitors.py` |
| GET | `/api/keywords` | List keywords | — | **always `[]`** (hardcoded) | — | `keywords.py` |
| GET | `/api/content` | List posts | — | list of post dicts | — | `content.py:21` |
| GET | `/api/content/{post_id}` | Get post | path | post `{id, task_id, status, content_type, title, hook, body, cta, keywords[], hashtags[], visual_concept, sources_used[], created_at, duration_ms, linkedin_post_id?}` | 404 | `content.py:30` |
| POST | `/api/content/generate` | Generate post (bg) | `{topic: str}` | `{task_id, status:"QUEUED"}` | 400 topic missing | `content.py:52` |
| POST | `/api/content/{post_id}/review` | DRAFT/REVIEW → REVIEW | path, no body | post | **404** for missing post *and* invalid state | `content.py:157` |
| POST | `/api/content/{post_id}/approve` | DRAFT/REVIEW → APPROVED | path, no body | post | **404** for missing post *and* invalid state | `content.py:183` |
| GET | `/api/creative` | List assets | — | list `{id, post_id, asset_type, file_path (absolute local path), mime_type, provider, created_at}` | — | `creative.py:20` |
| POST | `/api/creative/generate` | Generate image for post (bg) | `{post_id: str}` | `{task_id, status:"QUEUED"}` | 400 missing, 404 unknown post | `creative.py:29` |
| GET | `/api/linkedin/status` | Connection status | — | mock: `{connected:true, provider:"mock", account}`; real: `{connected:false, provider:"linkedin"}` unless store account set (never set) | 500 if provider fails | `linkedin.py:16` |
| GET | `/api/linkedin/account` | Account info | — | `LinkedInAccountInfo {provider, account_id, display_name, account_type, connected}` | **500** in real mode without token | `linkedin.py:60` |
| POST | `/api/linkedin/publish/{post_id}` | Publish approved post (synchronous) | path, no body | `{agent, task_id:"publish-<id>", status:"PUBLISHED", post_id, linkedin_post_id, provider, duration_ms}` or `{status:"ALREADY_PUBLISHED", linkedin_post_id}` | 404 unknown; 400 not APPROVED; 500 provider error | `linkedin.py:83` |
| GET | `/api/calendar` | List schedules | — | list `{id, post_id, scheduled_at (ISO), status, created_at, result?, error?}` | — | `calendar.py:16` |
| POST | `/api/calendar/schedule` | Schedule publish | `{post_id, scheduled_at: ISO-8601}` (naive = UTC) | schedule record `status:"SCHEDULED"` | 400 missing/invalid/not approved/already published/not found | `calendar.py:27` |
| POST | `/api/calendar/{scheduled_id}/cancel` | Cancel pending schedule | path | `{id, status:"CANCELLED"}` | 404 unknown or already fired | `calendar.py:84` |
| GET | `/api/analytics` | Analytics | — | `{available:false, message, records:[]}` | — | `analytics.py` |
| GET | `/api/memory` | List memories | — | list `{id, content, memory_type, metadata}` | — | `memory.py:13` |
| GET | `/api/memory/search?q=` | Keyword search (top 5) | `q` required | list of memories | 422 missing `q` | `memory.py:22` |
| GET | `/api/memory/company` | Brand profile | — | company_profile dict | — | `memory.py:35` |
| GET | `/api/voice/status` | Voice status | — | `{enabled:false, provider:"mock"}` (hardcoded) | — | `voice.py` |
| WS | `/ws` | Event stream | send `{"type":"ping"}` → `{"type":"pong"}` | on connect `{"type":"connection.ready"}` | — | `websocket.py:64` |

## Intent classification for `/api/amy/command`

Evaluated in order (`orchestrator/router.py`), first match wins:

| Order | Intent | Example triggers | Agent run |
|---|---|---|---|
| 1 | `LINKEDIN_SCHEDULE` | "schedule", "scheduled" | none — task stuck `CREATED` (bug) |
| 2 | `LINKEDIN_PUBLISH` | "publish", "post on linkedin" | linkedin — always FAILS `post_id is required.` (bug) |
| 3 | `CREATIVE_GENERATION` | "create … image", "make … visual", "generate … creative" | creative on latest post |
| 4 | `CONTENT_GENERATION` | "create/write/generate … post", "content", "linkedin post" | content |
| 5 | `COMPETITOR_RESEARCH` | "competitor(s)", "competition", "competitive" | competitor |
| 6 | `KEYWORD_RESEARCH` | "keyword(s)", "hashtag(s)", "search term(s)" | keyword |
| 7 | `RESEARCH` | "research", "trend(s)", "news", "what's new" | research |
| — | `GENERAL` | anything else | none — task COMPLETED "not implemented yet" |

## WebSocket events (server → client, broadcast to **all** connections)

| type | fields | emitted by |
|---|---|---|
| `connection.ready` | message | on connect |
| `pong` | — | reply to ping |
| `task.created` | task_id, intent, command? | amy, content routes |
| `task.started` | task_id, intent | executor, content, creative |
| `task.completed` | task_id, result (may include `post_id`), progress? / intent? | executor, content, creative |
| `task.failed` | task_id, error | executor, content, creative |
| `task.cancelled` | task_id | executor (only on asyncio cancellation) |
| `agent.started` / `agent.progress` / `agent.completed` | task_id, agent, progress, message? | executor |

`ConnectionManager.task_connections` (per-task subscriptions) exists but the endpoint never
passes a `task_id`, so it is unused. The publish route and scheduler emit **no** WS events.

## Task status values

Written in practice: `CREATED`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCEL_REQUESTED`,
`CANCELLED`. `QUEUED` is only returned in HTTP responses (never stored). Enum
`app/tasks/task_states.py` also defines `WAITING_FOR_INPUT`, `WAITING_FOR_APPROVAL`, `SCHEDULED`.

## Post status values

`DRAFT` → `REVIEW` → `APPROVED` → `PUBLISHED`; via calendar `SCHEDULED` → (`FAILED` today).

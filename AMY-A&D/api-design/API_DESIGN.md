# AMY API Design (v1)

Base URL: `/api/v1` (legacy alias `/api`, hidden from OpenAPI — see ADR-003).
Interactive docs: `GET /docs` on the backend. Detailed request/response
examples from the audit: `../research/initial-audit/API_REFERENCE.md`
(paths there use the old `/api` prefix).

## Conventions

| Topic | Rule |
|---|---|
| Success | `200 {"success": true, "data": …}` |
| Errors (AMY) | `{"success": false, "error": {"code", "message", "details"}}` with HTTP status from the exception |
| Errors (FastAPI) | `{"detail": …}` (HTTPException / validation). The frontend client normalises both. Unifying on the AMY shape is planned. |
| Writes | Must send header `X-AMY-Client: <client-name>`, else `403 CLIENT_HEADER_REQUIRED` |
| IDs | UUID strings (research uses a nanosecond timestamp string) |
| Times | float epoch seconds; scheduling input is ISO-8601 (`scheduled_at`) |
| AI errors | `AI_NOT_CONFIGURED` 503 · `AI_TIMEOUT` 504 · `AI_RATE_LIMITED` 429 · `AI_BAD_RESPONSE` 502 · `AI_PROVIDER_ERROR` 502 — never name the vendor |

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness + service states (`ai: mock|configured|not_configured`) |
| GET | `/settings` | Non-secret runtime settings |
| GET | `/agents` | Agent registry |
| POST | `/amy/command` | `{message}` → `{task_id, intent, status, message}`; runs in background |
| GET/POST | `/tasks`, `/tasks/{id}` | List / create / read tasks |
| POST | `/tasks/{id}/cancel` | Cancel a running task (finished tasks unchanged) |
| GET | `/research`, `/research/{id}` | Research reports |
| GET | `/competitors`, `/keywords` | Currently always `[]` (results not stored — TD-11) |
| GET | `/content`, `/content/{id}` | Posts |
| POST | `/content/generate` | `{topic}` → background content task |
| POST | `/content/{id}/review` | DRAFT → REVIEW |
| POST | `/content/{id}/approve` | REVIEW → APPROVED |
| GET/POST | `/creative`, `/creative/generate` | Assets / `{post_id}` → visual |
| GET | `/linkedin/status`, `/linkedin/account` | Connection state |
| POST | `/linkedin/publish/{post_id}` | Publish an APPROVED post |
| GET | `/calendar` | Scheduled posts |
| POST | `/calendar/schedule` | `{post_id, scheduled_at}` (APPROVED posts only) |
| POST | `/calendar/{id}/cancel` | Cancel schedule; post returns to APPROVED |
| GET | `/memory`, `/memory/search?q=`, `/memory/company` | Memories and brand profile |
| GET | `/analytics`, `/voice/status` | Stubs |
| WS | `/ws` | Server → client task events (`task.created/started/completed/failed`, `agent.*`); client may send `{"type":"ping"}` |

## Planned changes (v1-compatible)
1. Pydantic request models with `max_length` limits (S-6).
2. One error shape for all errors.
3. Authentication header (token) once auth exists.

# Security Audit

*Commit `f44565d`, 2026-12-09. Scope: full repository + local runtime probes in mock mode.
No credentials were created, rotated or used. No secret values are reproduced here.*

## Context

AMY is designed as a **local single-user tool** (binds to `127.0.0.1`). That reduces exposure
but does **not** remove browser-borne attacks: any website the operator visits can talk to
`127.0.0.1:8000`. In real mode the backend holds an OpenAI key and a LinkedIn token capable of
**posting publicly on the company page**, so the human-approval gate is the key safety control.

## Findings

| ID | Severity | Finding | Evidence | Impact | Recommendation |
|---|---|---|---|---|---|
| S-1 | **P0** (real mode) | **Cross-site approval bypass & publish.** `/ws` accepts any `Origin` and broadcasts every task result (incl. `post_id`) to all sockets; body-less POSTs (`/api/content/{id}/approve`, `/api/linkedin/publish/{id}`, `/api/tasks/{id}/cancel`, `/api/calendar/{id}/cancel`) are CORS "simple requests" executed without preflight. | `api/websocket.py:64-89` (no origin check); `content.py:183`, `linkedin.py:83`; verified chain S-T4 in TESTING_REPORT.md | A malicious page open in the operator's browser can approve and publish any generated draft to LinkedIn without human review; can also cancel schedules. | Check `websocket.headers["origin"]` against `cors_origin_list`; require a JSON body or custom header (e.g. `X-AMY-Client`) on state-changing POSTs so a preflight is forced; add a local API token. |
| S-2 | P1 | **No authentication or authorization anywhere.** | `middleware/authentication.py` is a pass-through and is not registered in `main.py`; `security/*` placeholders | Anyone who can reach the port (other local users, LAN if bound to 0.0.0.0, forwarded ports) has full control incl. publishing. | Add at least a shared-secret/session token; keep binding to 127.0.0.1; document never exposing the port. |
| S-3 | P1 | **Prompt-injection path to publishing.** Web-search results and research output are concatenated into later prompts; content agent output becomes post text that can be published. | `research_agent/agent.py:184-218`, `content_agent/agent.py:142-176,289-319` | Hostile web content could steer generated posts. Mitigated only by human approval (which S-1 can bypass). | Keep mandatory human approval; display full post text before approve; fix S-1. |
| S-4 | P2 | **No rate limiting / cost control.** Every command can trigger multiple paid OpenAI calls (search + structured output + image). | `middleware/rate_limit.py` no-op, unregistered; `TASK_MAX_RETRIES`/timeout settings unused | Cost exhaustion, especially combined with S-1/S-2. | Per-process request limits; cap concurrent tasks; budget alerts. |
| S-5 | P2 | **Token storage.** LinkedIn token comes from plain env var; model `linkedin_accounts.access_token_encrypted` exists but `security/encryption.py` is a placeholder. | `providers/linkedin/factory.py:18-34`; `models/linkedin_account.py` | Fine for local env vars; risky if tokens are later written to the DB unencrypted. | Implement encryption before persisting tokens; prefer OS keychain. |
| S-6 | P2 | **Unbounded inputs.** `payload: dict` endpoints accept any size; `message`/`topic` length unchecked (only `TaskCreate.command` ≤5000). In-memory store grows without limit. | `amy.py:22-32`, `content.py:52-69`, `in_memory_store.py` | Memory exhaustion; large prompts → cost. | Pydantic request models with `max_length`; cap stored records. |
| S-7 | P2 | **Local filesystem paths disclosed.** `/api/creative` returns absolute `file_path`. | `creative_agent/agent.py:264-266,354-356` | Minor info disclosure (username, directory layout). | Return relative paths or an asset URL. |
| S-8 | P3 | **Default DB credentials** (`amy`/`amy`) in `docker-compose.yml`, `alembic.ini:4`, `config.py:19`, `.env.example:7`; Postgres published on `0.0.0.0:5432` by compose default. | files listed | Dev-only, but container is reachable from the LAN when running. | Bind to `127.0.0.1:5432:5432`; read password from `.env`. |
| S-9 | P3 | `debug=True` default → SQLAlchemy `echo=True` (SQL logging) once DB is used; `app_env=development` default. | `config.py:15`, `database/session.py:17` | Verbose logs may contain data. | Default `debug=False`; separate SQL echo flag. |
| S-10 | P3 | WebSocket broadcasts **all** tasks to **all** clients (no per-task scoping; `task_connections` unused). | `websocket.py:45-58` | Data exposure to any connected client (see S-1). | Scope subscriptions; authenticate sockets. |
| S-11 | P3 | Error handling: generic 500 hides details (good); but `str(exc)` of provider exceptions is stored in tasks and broadcast. Today messages are generic ("OpenAI request failed."). | `executor.py:349-360`, `openai/client.py:72-74` | Low; watch that future errors don't include tokens/URLs with secrets. | Keep sanitising provider errors. |

## Checklist results

| Area | Status |
|---|---|
| Registration / login / logout / sessions / passwords | **Not implemented** (no users) |
| Token handling | Static env tokens only; never logged by app code |
| OAuth | Not implemented (placeholders + unused env vars) |
| RBAC / route protection / API authorization | None |
| CORS | Restricted to `CORS_ORIGINS` (default localhost:5173) with `allow_credentials=True`, all methods/headers — verified foreign preflight rejected. Does **not** protect WebSockets or simple requests. |
| CSRF | No tokens. JSON-body endpoints effectively protected (non-JSON → 422, JSON → preflight). Body-less POSTs **vulnerable** (S-1). |
| XSS | React escapes text; no `dangerouslySetInnerHTML`. Generated SVG is written to disk but not served. Low risk today. |
| SQL/NoSQL injection | No DB queries at runtime; SQLAlchemy ORM used in `init_db.py` (parameterised). N/A. |
| Input validation | Minimal manual checks; see S-6. |
| File upload | No upload endpoints (`python-multipart` is installed but unused). |
| Path traversal | Output filenames are server-generated UUIDs — safe. |
| SSRF | `OpenAIImageProvider` downloads `image_data.url` returned by OpenAI (trusted source). `OpenAIWebSearchProvider.fetch(url)` passes URL to OpenAI, never fetched locally. Low. |
| Secret management | `.env` and `.env.*` git-ignored (except `.env.example`, which contains no secrets). `pydantic-settings` loads `<repo-root>/.env`. **No secrets found in tracked files or git history** (pattern scan for keys/tokens/passwords; only the dev DB default above). |
| Sensitive data in logs | None observed; `/api/settings` exposes no keys (verified). |
| Dependency hygiene | Loose upper bounds (`<1`, `<3`); no lockfile for Python; `npm ci` lockfile present. Unused frontend deps increase surface slightly. |

## Priority recommendations

1. Fix S-1 before ever running with `MOCK_MODE=false` and a real LinkedIn token (WS origin
   check + force preflight/require token on state-changing routes).
2. Add a minimal local auth token (S-2).
3. Add request models with length limits and a concurrency/cost cap (S-4, S-6).
4. Bind Postgres to localhost and move dev credentials to `.env` (S-8).

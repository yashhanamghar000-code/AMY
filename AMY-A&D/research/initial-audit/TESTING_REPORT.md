# Testing Report

*Executed 2026-12-09 against commit `f44565d` on Linux (Python 3.12, Node 22, Chromium via
Playwright). Backend in default **mock mode** unless noted; no `.env` file; storage redirected
to a temp directory. No external API was called. Test drivers were throwaway scripts outside the
repository (not committed).*

## Summary

| Suite | Result |
|---|---|
| Existing backend unit tests (`python -m pytest tests app/api/test_health.py`) | **5 passed** |
| Existing tests via plain `pytest` (configured `testpaths`) | **Collection error** — `No module named 'app'` |
| ruff (`E,F,I`) | **48 findings** (37 I001 import order, 8 F401 unused import, 2 E402, 1 F541) |
| mypy | **13 errors in 8 files** (incl. `app.models` missing `Agent`) |
| Frontend `tsc --noEmit` | **pass** |
| Frontend `vite build` | **pass** (233.6 kB JS / 72.7 kB gzip) |
| Backend startup (uvicorn) | **pass** — mock mode, 7 agents registered |
| Runtime API matrix (64 checks) | **51 pass · 11 fail · 2 notes** |
| UI matrix via Playwright (13 checks) | functional; 4 defects |
| Real mode w/o credentials | fails gracefully (task FAILED with clear error) except `/linkedin/account` → 500 |
| DB layer (import / alembic / seed) | **fails** (see DATABASE_DOCUMENTATION.md) |
| PostgreSQL | **not started** — schema cannot be created (DB-1/DB-2) and runtime doesn't use it |

Frontend tests, integration tests, e2e tests: **none exist** (`tests/e2e`, `backend/tests/api`,
`integration` contain only `.gitkeep`). CI workflows are empty (`on: []`).

## Existing unit tests

| Test | File | Result |
|---|---|---|
| test_research_command | `backend/tests/unit/test_router.py` | PASS |
| test_competitor_command | same | PASS |
| test_keyword_command | same | PASS |
| test_general_command | same | PASS |
| test_root_endpoint | `backend/app/api/test_health.py` (outside `testpaths`) | PASS |

Warnings: FastAPI `on_event` deprecation (`main.py:147`).

## Runtime API test matrix (mock mode)

| ID | Feature | Expected | Actual | Status |
|---|---|---|---|---|
| T01 | `GET /` | 200 online | online | PASS |
| T02 | `GET /api/health` | healthy | healthy, services hardcoded | PASS |
| T03 | `GET /api/agents` | 7 agents | 7 | PASS |
| T04 | `GET /api/settings` | no secrets | 7 non-secret keys | PASS |
| T05 | `GET /api/voice/status` | stub | `enabled:false` | PASS |
| T06 | `GET /api/linkedin/status` | mock connected | mock connected | PASS |
| T07 | `GET /api/linkedin/account` | mock account | mock account | PASS |
| T08 | `GET /api/memory/company` | brand profile | CTons Solutions | PASS |
| T09 | `GET /api/analytics` | stub | `available:false` | PASS |
| T10 | `/docs` | 200 | 200 | PASS |
| T11 | OpenAPI | routes listed | 30 paths / 31 operations (+ `/ws`) | PASS |
| T12 | Empty command | `EMPTY_COMMAND` | HTTP 200 `success:false` | PASS |
| T13 | "Research AI agent trends" | RESEARCH → COMPLETED | as expected | PASS |
| T14 | Research list | ≥1 | 1 | PASS |
| T15 | Get research by id | 200 | 200 | PASS |
| T16 | Unknown research | 404 | 404, `{detail}` (not AMY envelope) | PASS (note) |
| T17 | Competitor command | COMPLETED | COMPLETED | PASS |
| T18 | `GET /api/competitors` after run | results | `[]` (hardcoded; agent never stores) | **FAIL** |
| T19 | Keyword command | COMPLETED | COMPLETED | PASS |
| T20 | `GET /api/keywords` after run | results | `[]` (hardcoded; agent never stores) | **FAIL** |
| T21 | "Create a LinkedIn post about AI agents" | CONTENT → post | DRAFT post | PASS |
| T22 | `POST /content/generate` | COMPLETED | COMPLETED | PASS |
| T23 | Mock content varies by topic | different | identical title/body for all topics | NOTE |
| T24 | Generate empty topic | 400 | 400 | PASS |
| T25 | Unknown post | 404 | 404 | PASS |
| T26 | `POST /creative/generate` | asset | SVG asset created | PASS |
| T27 | Creative unknown post | 404 | 404 | PASS |
| T28 | "Generate an image for the post" | CREATIVE → COMPLETED | COMPLETED (latest post) | PASS |
| T29 | Publish unapproved | 400 | 400 | PASS |
| T30 | Submit for review | REVIEW | REVIEW | PASS |
| T31 | Approve | APPROVED | APPROVED | PASS |
| T32 | Publish approved | PUBLISHED | `MOCK_POST_…` | PASS |
| T33 | Re-publish | rejected | 400 (status PUBLISHED) | PASS |
| T34 | Approve a published post | 409-type error | 404 | NOTE (wrong status code) |
| T35 | Review unknown post | 404 | 404 | PASS |
| T36 | Schedule unapproved | 400 | 400 | PASS |
| T37 | Schedule invalid date | 400 | 400 | PASS |
| T38 | Schedule missing date | 400 | 400 | PASS |
| T39 | Schedule approved post +2 s | SCHEDULED | SCHEDULED | PASS |
| T40 | Scheduled job publishes | PUBLISHED | schedule `FAILED` "Only APPROVED posts can be published."; post `FAILED` | **FAIL** |
| T41 | Cancel schedule | CANCELLED | CANCELLED | PASS |
| T42 | Post after cancel | publishable | stuck `SCHEDULED`; publish → 400 | **FAIL** |
| T43 | Cancel unknown schedule | 404 | 404 | PASS |
| T44 | "Schedule a post for tomorrow" | task ends FAILED with message | task stuck `CREATED`; "Task exception was never retrieved" in log | **FAIL** |
| T45 | "Publish the latest post" | publishes | FAILED "post_id is required." | **FAIL** |
| T46 | "Show me my dashboard" | GENERAL → COMPLETED | as expected | PASS |
| T47 | UI button text "Activate Creative agent" | creative | GENERAL (no agent) | **FAIL** |
| T48 | UI button text "Activate LinkedIn agent" | linkedin | GENERAL (no agent) | **FAIL** |
| T49 | "Write a LinkedIn post about how to publish faster" | CONTENT | LINKEDIN_PUBLISH → FAILED | **FAIL** |
| T50 | `POST /api/tasks` | CREATED | CREATED (never executed) | PASS |
| T51 | `POST /api/tasks` empty command | 422 | 422 | PASS |
| T52 | Cancel task | CANCEL_REQUESTED | CANCEL_REQUESTED | PASS |
| T53 | Cancel unknown task | 404 | 404 | PASS |
| T54 | Cancel a just-completed task | unchanged / CANCELLED | `COMPLETED` (progress 100) overwritten to `CANCEL_REQUESTED`; code shows cancel never stops a running agent | **FAIL** |
| T55 | Task list shared across routers | all tasks | 16 | PASS |
| T56 | Memory list | ≥1 | 3 | PASS |
| T57 | Memory search | hits | 3 | PASS |
| T58 | Memory search w/o `q` | 422 | 422 | PASS |
| T59 | CORS allowed origin | echoed | echoed | PASS |
| T60 | CORS foreign origin preflight | rejected | 400, no ACAO | PASS |
| T61 | Malformed JSON | 422 | 422 | PASS |
| T62 | Unauthenticated access | 401 | 200 (no auth) | **FAIL** (by design today) |
| T63 | WS connect + ping | ready, pong | ready, pong | PASS |
| T64 | WS task events | task.* / agent.* | all observed | PASS |

### Security probes (mock mode)

| ID | Probe | Result |
|---|---|---|
| S-T1 | Cross-origin `text/plain` / form POST to JSON endpoints | 422 — JSON parsing blocks simple-request CSRF on body endpoints |
| S-T2 | Cross-origin WebSocket (`Origin: http://evil.example`) | **accepted**, receives all events |
| S-T3 | Cross-origin body-less `POST /api/tasks/{id}/cancel` | **200 — executed** |
| S-T4 | Chain: foreign WS learns `post_id` → foreign `POST /content/{id}/approve` → `POST /linkedin/publish/{id}` | **APPROVED then PUBLISHED (mock)** — approval gate bypass |

### Real mode without credentials (`MOCK_MODE=false`, no keys, port 8001)

| Check | Result |
|---|---|
| Research / content command | task `FAILED`, error `OPENAI_API_KEY is not configured.` (graceful) |
| `/api/health` | still reports `openai: "mock"` (label = "no key", misleading) |
| `/api/linkedin/status` | `connected:false` (store account never set — would stay false even with a token) |
| `/api/linkedin/account` | **500 INTERNAL_ERROR** |

## UI test matrix (Playwright, Chromium, 1440×900 and 390×844)

| ID | Check | Result |
|---|---|---|
| U01 | Landing page loads, title "CTons AMY" | PASS |
| U02 | Typed command reaches backend, task id shown | PASS |
| U03 | Completion reflected in UI | **FAIL** — stays "WORKING"/"RESEARCH ACTIVE" indefinitely |
| U04 | Quick command "Create content" | PASS |
| U05 | Sidebar "Creative" click | **FAIL** — UI claims "Creative Agent activated… running" while backend intent is GENERAL |
| U06 | ⚙ settings button | no-op |
| U07 | Empty command ignored | PASS |
| U08 | Network usage | only `POST /api/amy/command` (no task polling, no WS) |
| U09 | Mobile 390 px | no horizontal overflow — PASS |
| U10 | Backend unreachable | ERROR state + message — PASS |
| U11 | Buttons without accessible name | ⚙ button — **a11y defect** |
| U12 | Textarea label | none — **a11y defect** |
| U13 | Clickable `div` agent nodes (not keyboard reachable) | 6 — **a11y defect** |
| — | Browser console | no errors |

## Not tested (and why)

| Area | Reason |
|---|---|
| Real OpenAI calls (research/content/creative/search) | no API key; would incur cost — not attempted |
| Real LinkedIn publishing | no token; would publish publicly — must not be tested without approval |
| PostgreSQL / Alembic / seeding | schema cannot be built (DB-1, DB-2); destructive reset script excluded |
| Voice (server STT/TTS/wake word) | placeholders only; browser speech recognition needs a microphone |
| Registration / login / logout / authorization | do not exist |
| Docker images | Dockerfiles are placeholders |
| Load / concurrency | out of scope; noted risks in TECHNICAL_DEBT.md |
| Windows scripts | placeholders; audit ran on Linux |

## Reproducing

Start backend + frontend per SETUP_AND_EXECUTION.md, then exercise endpoints with `/docs` or
`curl`. A future step is to convert the matrix above into `backend/tests/api/` pytest cases
(using `httpx.ASGITransport`, as `app/api/test_health.py` already does).

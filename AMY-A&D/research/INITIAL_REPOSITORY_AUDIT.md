# Initial Repository Audit (pre-migration)

| | |
|---|---|
| Repository | `samruddhi-104/AMY-Linkedin-Manager` |
| Audited commit | `f44565d` "Initial CTons AMY AI agent system" (branch `main`, single commit, author `samruddhi-104`) |
| Audit date | 2026-12-09 |
| Method | Static reading of every source file + runtime verification (64 API checks, 13 UI checks, unit tests, lint, type-check, build) |
| Detailed reports | [`initial-audit/`](initial-audit/) (12 documents written during the audit; file paths in them refer to the **old** layout) |

This document is the entry point. It summarises what existed **before** the
restructuring into `AMY-backend / AMY-frontend / AMY-Deployment / AMY-A&D`,
and links to the detailed findings. The restructuring itself is described in
[`../development-plans/MIGRATION_MAPPING.md`](../development-plans/MIGRATION_MAPPING.md)
and [`../development-plans/MIGRATION_PROGRESS.md`](../development-plans/MIGRATION_PROGRESS.md).

## 1. What the product is

A local, single-user AI command centre for CTons Solutions that turns natural
language commands into LinkedIn marketing work: research → competitor and
keyword analysis → post drafting → image generation → human approval →
publish or schedule.

## 2. Old repository layout (commit f44565d)

```
backend/            FastAPI app (app/), tests/, alembic/, requirements*.txt, seed.py
frontend/           React 19 + TS + Vite; the whole UI in src/App.tsx (891 lines)
docker/             placeholder Dockerfiles (1 line each) + postgres README
docker-compose.yml  pgvector Postgres only
docs/               placeholder markdown (1-3 lines each)
prompts/            placeholder prompt files
database/           placeholder READMEs + empty migrations dir
scripts/            placeholder .bat/.ps1 + broken reset_database.py
tests/              empty e2e/fixtures dirs
.github/workflows/  two workflows with `on: []` (never run)
```

About 180 of the ~390 tracked files were one-line placeholders
("Placeholder: implementation will be added later").

## 3. What actually worked (verified at runtime)

* Backend in **mock mode** (default): command routing, all six working agents
  (research, competitor, keyword, content, creative, LinkedIn) with
  deterministic fake output, content approval workflow, mock publishing,
  in-memory memory search, WebSocket broadcast of task events.
* Frontend: one dashboard page that posts the command and shows a guessed agent.
* Real mode existed only for OpenAI (Responses API + web search, Images API)
  and LinkedIn (`/rest/posts`), untested without credentials.
* **No Gemini integration existed** in the code base (OpenAI only).

## 4. Architecture as found

```
Browser ──fetch──▶ /api/amy/command ──▶ CommandRouter (regex) ──▶ TaskExecutor
                                                              (asyncio.create_task)
                                                                   │
                     ┌───────────────── agents ◀──────────────────┘
                     │  research / competitor / keyword / content / creative / linkedin
                     ▼
            providers/openai (direct SDK use)    providers/linkedin    providers/search
                     │
                     ▼
            InMemoryStore singleton  (all data; lost on restart)
            /ws  broadcast-only event bus
```

Full diagrams: [`initial-audit/ARCHITECTURE.md`](initial-audit/ARCHITECTURE.md).

## 5. Key problems found

| ID | Severity | Finding | Status after migration |
|---|---|---|---|
| S-1 / TD-01 | P0 | Cross-site approval/publish: `/ws` accepted any Origin; body-less POSTs executed cross-site | **Fixed**: WS origin allow-list + required `X-AMY-Client` header on writes (tests) |
| S-2 | P1 | No authentication at all | Open (planned; see security/SECURITY.md) |
| TD-02 | P1 | Scheduled publishing always failed (status set to SCHEDULED, agent required APPROVED) | **Fixed** (integration test publishes a scheduled post) |
| TD-38 | P2 | Cancelled schedule left post stuck SCHEDULED | **Fixed** (post returns to APPROVED) |
| TD-03 | P1 | DB layer unimportable (`models/agent.py` held a copy of LinkedInAgent; greenlet missing; seed import wrong) | **Fixed**: `Agent` model, greenlet pinned, seed import fixed; 24 tables created and agents seeded on PostgreSQL 16 (pgvector needs the pgvector image) |
| TD-04 | P1 | NL "schedule…" commands left task stuck in CREATED | **Fixed**: task fails cleanly with guidance |
| TD-05 | P1 | NL "publish…" always fails (`post_id is required`) | Open (by design until a post-selection step exists) |
| TD-06 | P1 | "write a post about publishing" routed to publish | **Fixed** (content-first rule + tests) |
| TD-07 | P1 | Cancel only set CANCEL_REQUESTED and overwrote finished tasks | **Fixed**: running job cancelled; finished tasks untouched |
| TD-08 | P2 | UI stuck on WORKING; claimed an agent ran for GENERAL intents | **Fixed**: UI follows the task (poll + WS) and reports the real outcome |
| TD-14 | P2 | Two error shapes (`detail` vs `error`) | Mitigated: frontend client normalises both; backend unchanged |
| TD-15 | P2 | Blank `.env` values overrode model defaults | **Fixed** (validators) |
| TD-16/17 | P2 | Plain `pytest` failed; 5 tests; CI no-ops | **Fixed**: 37 backend + 11 frontend tests; real GitHub workflows + Jenkinsfile |
| TD-22 | P3 | Health endpoint named the AI vendor | **Fixed**: reports `ai: mock|configured|not_configured` |
| TD-24 | P2 | OpenAI client per call, no timeout/retry policy | **Fixed** via `app/ai` manager (timeouts, retries) |
| TD-26/27 | P3 | ~180 placeholders, `.js`+`.ts` duplicates | Frontend placeholders removed and replaced by real modules; backend placeholders kept (documented) |
| TD-28 | P3 | `tsconfig.tsbuildinfo` tracked | **Fixed** (untracked + ignored) |
| TD-37 | P3 | `.venv/` not ignored | **Fixed** |
| S-8 | P3 | `amy/amy` DB credentials, Postgres on 0.0.0.0 | Mitigated: password from env (dev-only default), Postgres no longer published |
| S-9 | P3 | `debug=True` default (SQL echo) | **Fixed** (`debug=False`) |

Everything else in [`initial-audit/TECHNICAL_DEBT.md`](initial-audit/TECHNICAL_DEBT.md)
and [`initial-audit/SECURITY_AUDIT.md`](initial-audit/SECURITY_AUDIT.md) remains
open unless listed above.

## 6. Hardcoded data inventory

| Data | Where (old) | Decision |
|---|---|---|
| CTons company / brand profile (≈60 lines) | `services/in_memory_store.py` `__init__` | **Moved** to `AMY-backend/config/company_profile.json` (path via `COMPANY_PROFILE_PATH`) |
| Model names `gpt-5.6`, `gpt-image-2` | `config.py` | Kept as overridable defaults; Claude default `claude-opus-5-5` added |
| DB URL `amy:amy@localhost` | `config.py`, `.env.example`, `alembic.ini`, compose | Compose now reads password from env; config default kept for local dev only |
| CORS origins, timezone `Asia/Kolkata` | `config.py` | Kept as env-overridable defaults (legitimate) |
| Agent display metadata, quick commands, intent→agent map | `App.tsx` | Moved to `AMY-frontend/src/constants/agents.ts` (legitimate UI constants) |
| Mock research/content/SVG data | agents' mock branches | Kept: mock mode is a deliberate feature |
| Backend URL `127.0.0.1:8000` | `vite.config.ts` | Now `VITE_API_PROXY_TARGET` (default unchanged) |

## 7. Secrets check

No API key, token, password or private key was found in tracked files (pattern
scan + manual review). The only credentials in the repo were the local
development database defaults `amy/amy` (see S-8). No `.env` file is tracked.

## 8. Verification baseline (before migration)

* `python -m pytest tests app/api/test_health.py` → 5 passed (plain `pytest` failed).
* ruff: 48 findings · mypy: 13 errors · `tsc --noEmit`: pass · `npm run build`: pass.
* Runtime: 64 API checks → 51 pass, 11 fail, 2 notes; 13 UI checks
  ([`initial-audit/TESTING_REPORT.md`](initial-audit/TESTING_REPORT.md)).

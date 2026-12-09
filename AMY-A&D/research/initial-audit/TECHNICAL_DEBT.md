# Technical Debt & Improvement Register

*Commit `f44565d`, audit 2026-12-09. "Verified" = reproduced at runtime; otherwise established
by code reading. Priorities: P0 critical security/data integrity · P1 major functional ·
P2 important technical/performance · P3 minor/cleanup. **Nothing here has been changed.***

## P0

### TD-01 Cross-site approval bypass and publish (security) — Verified
- **Evidence:** `backend/app/api/websocket.py:64-89` accepts any origin and broadcasts results
  containing `post_id`; `content.py:183` approve and `linkedin.py:83` publish are body-less POSTs.
- **Impact:** with real LinkedIn credentials, any web page can publish unreviewed posts.
- **Root cause:** no auth, no WS origin check, state changes reachable via CORS simple requests.
- **Fix:** WS origin allow-list; require custom header/JSON body or API token on mutating routes.
- **Risk of change:** low; frontend sends JSON already — add the header in `App.tsx` fetch.

## P1

### TD-02 Scheduled publishing always fails — Verified (T40)
- **Evidence:** `scheduler/service.py:76` sets post `SCHEDULED`; `_wait_and_publish` → `LinkedInAgent.run`
  rejects non-`APPROVED` (`agents/linkedin_agent/agent.py:68-74`); failure sets post `FAILED` (`service.py:150`).
- **Fix:** keep post `APPROVED` while scheduled (track schedule separately) or let the agent accept
  `SCHEDULED` when invoked by the scheduler.
- **Risk:** low; touches scheduler + agent guard; add a test.

### TD-03 Database layer cannot be imported or created — Verified
- **Evidence:** `models/agent.py` is a copy of `LinkedInAgent` (no `Agent` model) → ImportError in
  `models/__init__.py:1`; `agent_runs`/`agent_logs` FKs to missing `agents` table; SQLAlchemy 2.1
  without `greenlet`; `seed.py:3` wrong module path; `scripts/database/reset_database.py` wrong import root.
- **Impact:** Alembic, seeding, persistence all blocked.
- **Fix:** write real `Agent` model (fields used by `init_db.seed_agents`: name, display_name,
  description, version, status, enabled, capabilities); add `sqlalchemy[asyncio]` (or `greenlet`);
  fix import paths; generate initial migration.
- **Risk:** medium — schema decisions; no runtime path depends on it yet.

### TD-04 Natural-language schedule commands hang — Verified (T44)
- **Evidence:** `orchestrator/executor.py:158-167` raises before `try` → task stays `CREATED`;
  asyncio "Task exception was never retrieved".
- **Fix:** move inside try / mark task FAILED with the message; or implement NL scheduling.
- **Risk:** low.

### TD-05 Natural-language publish commands always fail — Verified (T45)
- **Evidence:** `executor.py:290-294` passes `{"topic": command}`; `LinkedInAgent` requires `post_id`.
- **Fix:** resolve a target post (e.g. latest APPROVED) or ask for one; never auto-approve.
- **Risk:** low–medium (must not weaken approval).

### TD-06 Router precedence misclassifies content requests — Verified (T49)
- **Evidence:** `orchestrator/router.py:90-110` tests SCHEDULE and PUBLISH patterns before CONTENT;
  "write a post about publishing/scheduling" fails.
- **Fix:** require stronger publish phrasing (e.g. "publish post …") or check content verbs first;
  extend `tests/unit/test_router.py`.
- **Risk:** low, covered by unit tests.

### TD-07 Task cancellation is ineffective and corrupts state — Verified (T54)
- **Evidence:** `task_manager.py:43-51` only writes `CANCEL_REQUESTED` (no status guard);
  `AgentManager.cancel` never called; asyncio tasks not tracked (`amy.py:67`).
- **Fix:** keep task handles; `task.cancel()`; refuse cancel for terminal states.
- **Risk:** low.

### TD-08 Frontend never reflects task outcome; misreports activation — Verified (U03, U05)
- **Evidence:** `App.tsx` only calls `/api/amy/command`; `intentToAgent[...] || localAgentId`
  fallback (`App.tsx:284-286`); agent buttons send "Activate X agent" which backend routes to GENERAL
  for Creative/LinkedIn (T47-48).
- **Fix:** subscribe to `/ws` (already emits events) or poll `/api/tasks/{id}`; show results;
  treat `GENERAL` honestly.
- **Risk:** low (UI only).

### TD-09 No UI for the core approval/publish workflow
- **Evidence:** review/approve/publish/schedule/research/assets endpoints have no frontend.
- **Impact:** human-in-the-loop flow only usable through Swagger/curl.
- **Fix:** add Content/Calendar views (placeholder `pages/` folders already exist).

## P2

| ID | Issue | Evidence | Recommendation |
|---|---|---|---|
| TD-10 | All data in memory; lost on restart; schedules lost | `services/in_memory_store.py` | Persist via fixed DB layer (TD-03) behind the same store interface |
| TD-11 | Competitor & keyword results discarded; endpoints hardcode `[]` (T18, T20) | `competitors.py`, `keywords.py`; agents don't call `store.add_*` | Store results; read from store |
| TD-12 | Fire-and-forget `asyncio.create_task` without references or supervision | `amy.py:67`, `content.py:144`, `creative.py:126` | Keep a task registry; log/mark failures |
| TD-13 | Duplicate orchestration paths: content/creative routes reimplement executor logic; `BasicPlanner`/`WorkflowEngine`/`dependencies.py`/`permissions.py` unused | `content.py:78-142`, `creative.py:68-124`, `planner.py`, `executor._build_plan` | Route all work through `TaskExecutor` |
| TD-14 | Inconsistent error contract: `HTTPException {detail}` vs `{success:false,error}`; `EMPTY_COMMAND` returns HTTP 200; state conflicts return 404 | routes; `amy.py:34-45`; `content.py:175-206` | Raise `AMYException` subclasses (defined but never used) with proper codes (409 for state) |
| TD-15 | `.env.example` blank model vars override defaults with `""`; relative `STORAGE_PATH` | `.env.example:10-12,25`; verified | Comment them out / provide values |
| TD-16 | `pytest` fails to collect without `python -m`; `test_health.py` outside `testpaths` | `pyproject.toml:7-9` | `pythonpath = ["."]`; move test under `tests/` |
| TD-17 | Minimal tests (5); CI workflows are no-ops; no frontend tests/lint | `.github/workflows/*.yml` | Add API tests from TESTING_REPORT matrix; enable CI |
| TD-18 | Mock content agent ignores topic (identical post) | `content_agent/agent.py:182-243` | Interpolate topic for realistic mock |
| TD-19 | Content agent uses *latest* research regardless of topic; NL creative uses *latest* post | `content_agent/agent.py:142-150`; `executor.py:264-274` | Match by task/topic; accept explicit ids |
| TD-20 | Duplicate-publish race: check happens before awaited provider call | `linkedin_agent/agent.py:80-145` | Mark post `PUBLISHING` before awaiting |
| TD-21 | `/api/linkedin/status` real mode depends on `store.linkedin_account` that is never set; `/account` → 500 | `linkedin.py:34-46,60-74`; verified | Use provider status; map errors to 4xx/503 |
| TD-22 | Health endpoint hardcodes service states; reports `openai: "mock"` when key missing in real mode | `health.py` | Derive from real config/probes |
| TD-23 | Python deps unpinned (no lock); loose ranges pulled SQLAlchemy 2.1 (greenlet issue) and FastAPI with `on_event` deprecation | `requirements.txt` | Add constraints/lock file; migrate to lifespan |
| TD-24 | OpenAI client created per call; no timeout/retry policy; model defaults hardcoded in `config.py` | `providers/factory.py:8-12`, `openai/client.py` | Reuse client; configure timeouts/retries |
| TD-25 | README says "skeleton only"; `PROJECT_STRUCTURE.md` says "no implementation"; `docs/**` & `prompts/**` placeholders | files | Update README; link to these docs |

## P3

| ID | Issue | Evidence |
|---|---|---|
| TD-26 | ~180 one-line placeholder files (tools/, security/, voice/, providers/voice|wakeword, schemas/<domain>, services/*, frontend hooks/services/stores/types, scripts, Dockerfiles, LICENSE) | file inventory |
| TD-27 | Every frontend placeholder duplicated as `.js` **and** `.ts` | `frontend/src/{hooks,services,stores,types}` |
| TD-28 | `frontend/tsconfig.tsbuildinfo` (build artifact) is tracked; `npm run build` dirties the tree | git ls-files |
| TD-29 | Unused frontend deps `axios`, `framer-motion`, `lucide-react`; empty `tailwind.config.js` | `package.json`, grep |
| TD-30 | ruff: 48 findings (import order, unused imports, mid-file imports in `linkedin.py:76-80`); mypy: 13 errors | lint runs |
| TD-31 | `linkedin_api_version` declared twice in Settings | `config.py:29,47` |
| TD-32 | `AgentResponse` duplicated in `schemas/__init__.py` and `schemas/agent.py`; `schemas/common.SuccessResponse` empty class; `openai/models.py` dataclasses unused | files |
| TD-33 | Registry vs class drift: versions differ, `enabled:false` never enforced, `capabilities` differ (`AGENT_PERMISSIONS` unused) | `agent_registry.py`, agents |
| TD-34 | Status strings mixed with enums; research id uses `time_ns` while others use UUID; timestamps are float epochs | agents, store |
| TD-35 | Accessibility: unlabeled ⚙ button & textarea; clickable `div`s; index keys | `App.tsx:474,650,752,813` |
| TD-36 | Duplicate empty migration dirs (`database/migrations`, `app/database/migrations`, `alembic/versions`) | tree |
| TD-37 | `.gitignore` ignores `venv/` but not `.venv/` | `.gitignore:7` |
| TD-38 | Scheduler cancel leaves post `SCHEDULED` (unrecoverable) — Verified T42 (could be P1 with TD-02) | `scheduler/service.py:162-181` |

## Performance notes

Not a concern at current single-user scale. Linear list scans in the store, per-call OpenAI
client construction, and sequential competitor searches (`competitor_agent/agent.py:139-152`,
could be `asyncio.gather`) are the only hotspots identified.

# CLAUDE.md — AMY LinkedIn Manager (CTons AMY)

Project memory for Claude Code. Verified against commit `f44565d` (2026-12-09 audit).
Detailed docs live in `docs/*.md` (top-level files, uppercase names). The lowercase
subfolders `docs/agents|api|architecture|...` and `prompts/` contain **placeholder
stubs only** — do not trust them as documentation.

## 1. Project identity

- **Name in code:** "CTons AMY" / "CTons JARVIS" (repo: `AMY-Linkedin-Manager`).
- **Purpose:** a *local, single-user* AI command center for **CTons Solutions** that turns
  natural-language commands into LinkedIn marketing work: research → competitor/keyword
  analysis → post drafting → image generation → human approval → publish/schedule.
- **Users:** one operator (the CTons marketing owner). No accounts, roles or auth exist.
- **Core workflow:** `POST /api/amy/command` → regex `CommandRouter` → intent → `TaskExecutor`
  runs one agent in a background asyncio task → results saved in `InMemoryStore` → events
  broadcast on `/ws`. Content lifecycle: `DRAFT → REVIEW → APPROVED → PUBLISHED`
  (`SCHEDULED`/`FAILED` via calendar).
- **Status:** early prototype. README.md claims "skeleton only" — that is stale; a working
  mock-mode backend and a one-page dashboard exist. ~180 files are 1-line placeholders.

## 2. Technology stack (verified)

| Layer | Tech |
|---|---|
| Backend | Python ≥3.12, FastAPI (resolved 0.166), Uvicorn, Pydantic v2 + pydantic-settings |
| AI | `openai` SDK ≥1 (resolved 2.54) — **Responses API** with `json_schema` strict output + `web_search` tool; Images API |
| LinkedIn | raw `httpx` to `https://api.linkedin.com` (`/v2/userinfo`, `/rest/posts`); mock provider by default |
| Persistence (actual) | `app/services/in_memory_store.py` — process-memory dicts/lists, lost on restart |
| Persistence (planned, broken) | SQLAlchemy 2 async + psycopg3, Alembic, PostgreSQL 17 + pgvector (docker-compose) |
| Frontend | React 19 + TypeScript 5.8 + Vite 6; plain CSS (`src/styles.css`); native `fetch`; browser Web Speech API |
| Unused deps | frontend: `axios`, `framer-motion`, `lucide-react`; tailwind config is an empty stub |
| Tooling | pytest + pytest-asyncio, ruff (E,F,I), mypy. No frontend tests/linter. CI workflows are empty placeholders. |

## 3. Repository map (only what is real)

```
backend/app/
  main.py                 FastAPI app, router registration, startup (seeds agent registry into store)
  config.py               Settings (env + <repo-root>/.env). MOCK_MODE switches all providers
  api/routes/*.py         15 routers under /api (see docs/API_REFERENCE.md)
  api/websocket.py        /ws ConnectionManager — broadcast-only event bus (+ ping/pong)
  orchestrator/router.py  CommandRouter: ordered regex intent classifier
  orchestrator/executor.py TaskExecutor: intent → agent plan → run → task updates + WS events
  orchestrator/task_manager.py thin wrapper over store tasks (many instances, one shared store)
  agents/<name>_agent/    research, competitor, keyword, content, creative, linkedin (analytics = stub)
  providers/openai|search|linkedin  provider abstraction + mock implementations + factories
  services/in_memory_store.py  THE data layer (global `store`) incl. hardcoded CTons brand profile
  services/approval_service.py DRAFT/REVIEW/APPROVED transitions
  services/memory_service.py   keyword-overlap "memory" search
  scheduler/service.py    asyncio.sleep-based one-shot publish scheduler (in-process)
  models/*.py             SQLAlchemy models — NOT used at runtime and currently unimportable
frontend/src/App.tsx      the entire UI (single component); main.tsx, styles.css
```
Placeholders (1 line, "implementation will be added later"): `security/`, `tools/`, `voice/`,
`providers/voice|wakeword`, `schemas/<domain>.py`, `services/*_service.py` (except approval/memory),
all `frontend/src/{hooks,services,stores,types}/*` (each duplicated `.js` + `.ts`), Dockerfiles,
CI workflows, `scripts/` (except `reset_database.py`), LICENSE.

## 4. Architecture essentials

- **Everything is in-memory.** `store` is a module-level singleton; all routers/agents import it.
  Restarting the backend wipes tasks, posts, research, assets, schedules.
- **Background work** = bare `asyncio.create_task(...)` in route handlers (`amy.py:67`,
  `content.py:144`, `creative.py:126`, `scheduler/service.py:78`). No queue, no persistence.
- **Mock vs real**: `settings.mock_mode` (default `True`) is checked inside each agent and in
  `providers/factory.py` / `providers/linkedin/factory.py`. Real mode needs `OPENAI_API_KEY`;
  LinkedIn real mode needs `LINKEDIN_ACCESS_TOKEN`, `LINKEDIN_AUTHOR_URN`, `LINKEDIN_API_VERSION`.
- **Agent contract**: subclass `BaseAgent`, implement `async run(task_id, input_data) -> dict`
  returning `{"agent","task_id","status","duration_ms","result",...}`; register in
  `orchestrator/agent_manager.py:AGENT_CLASSES`, `agents/agent_registry.py:AGENT_DEFINITIONS`,
  and `TaskExecutor._build_plan` + `CommandRouter` patterns.
- **Response envelope**: `{"success": true, "data": ...}`; AMYException handler returns
  `{"success": false, "error": {code,message,details}}`. BUT routes raise `HTTPException`, which
  returns FastAPI's `{"detail": ...}` — both shapes exist; clients must handle both.
- **Frontend ↔ backend**: only `POST /api/amy/command` is used (via Vite proxy `/api` →
  `127.0.0.1:8000`). The UI does not poll tasks or open the WebSocket.

## 5. Development commands (verified 2026-12-09, Linux, Python 3.12, Node 22)

```bash
# backend (from backend/)
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt -r requirements-dev.txt
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000      # http://127.0.0.1:8000/docs
.venv/bin/python -m pytest tests app/api/test_health.py            # 5 pass. Plain `pytest` FAILS (no pythonpath)
.venv/bin/ruff check .                                             # currently 48 errors (mostly import order)
.venv/bin/mypy app                                                 # currently 13 errors
# frontend (from frontend/)
npm ci
npm run dev                         # http://127.0.0.1:5173, proxies /api to :8000
npx tsc --noEmit -p .               # passes
npm run build                       # passes, but `tsc -b` rewrites tracked tsconfig.tsbuildinfo
```
`.venv/` is NOT in .gitignore (only `venv/`) — use `venv/` or a path outside the repo.
Do **not** run `backend/seed.py`, `alembic`, or `scripts/database/reset_database.py` expecting
success — all three are broken (see §8). `reset_database.py` is destructive (drop_all) — never
run without approval. No `.env` is required for mock mode.

## 6. Coding conventions (observed — follow them)

- Python: async FastAPI handlers; routers declare `APIRouter(prefix="/x", tags=["X"])` and are
  mounted in `main.py` with `prefix="/api"`. Many handlers take `payload: dict` and validate
  manually with `str(payload.get(...)).strip()` + `HTTPException(400)`.
- Very vertical formatting (one argument per line, wrapped expressions in parentheses,
  `# ----` / `# ====` section banners). Match it in touched files; don't reformat untouched code.
- Agents: module-level `*_SCHEMA` dict (OpenAI strict JSON schema, `additionalProperties: False`,
  all fields required) + matching Pydantic model in `schemas.py` + `SYSTEM_PROMPT` in `prompts.py`.
  Mock branch returns deterministic fake data; real branch calls `generate_json(...)`.
- Status strings are UPPERCASE literals (`"DRAFT"`, `"COMPLETED"`); enums exist in
  `app/tasks/task_states.py` but are used inconsistently.
- IDs: `str(uuid4())` (research uses `str(time.time_ns())`). Timestamps: `time.time()` floats.
- Frontend: function component + `useState`/`useMemo`, BEM-ish kebab-case CSS classes.

## 7. Development rules

1. Preserve the existing architecture and patterns; do not rewrite working modules.
2. No new dependencies without a clear need and user approval.
3. Change only what the task requires; no unrelated refactors or mass reformatting (ruff --fix).
4. Never expose secrets; never commit `.env`; never print key values.
5. No destructive DB actions (drop/reset/migrate down) without explicit approval.
6. Never commit or push without explicit permission. Work on the current branch unless told.
7. After changes run: `python -m pytest tests app/api/test_health.py`, `npx tsc --noEmit -p .`;
   for API changes, start uvicorn and exercise the endpoint.
8. Report files changed and their impact. Keep `MOCK_MODE=true` for local experiments.
9. Shared project with another developer: preserve git history and their conventions.

## 8. Known issues (verified at runtime unless noted) — full list in docs/TECHNICAL_DEBT.md

- **P0** Cross-origin chain: `/ws` accepts any Origin and broadcasts post IDs; body-less POSTs
  (`/content/{id}/approve`, `/linkedin/publish/{id}`) execute cross-site → approval bypass/publish.
  No authentication anywhere (`middleware/authentication.py` is a no-op, not registered).
- **P1** Scheduled publishing always fails: `scheduler/service.py:76` sets `SCHEDULED`, then
  `LinkedInAgent` requires `APPROVED` → schedule ends `FAILED`. Cancel leaves post stuck `SCHEDULED`.
- **P1** DB layer unusable: `models/agent.py` contains a copy of `LinkedInAgent` instead of an
  `Agent` model → `import app.models` raises ImportError; `agents` table missing for FKs;
  `seed.py` imports nonexistent `app.database.init_db`; SQLAlchemy 2.1 needs `greenlet`
  (not in requirements); `reset_database.py` uses wrong import root.
- **P1** NL "schedule…" commands leave task stuck in `CREATED` (exception before try in
  `executor.py:158`); NL "publish…" always fails (`post_id is required`); router checks
  `publish`/`schedule` first, so "write a post about publishing" fails.
- **P1** Cancel task only sets `CANCEL_REQUESTED` (no stop) and overwrites finished tasks.
- **P2** Competitor/keyword results are never stored; `/api/competitors` & `/api/keywords`
  hardcode `[]`. Analytics/voice are stubs. Mock content is identical for every topic.
- **P2** UI shows "X Agent activated" even when backend intent is GENERAL (no agent ran) and
  status stays "WORKING" forever (no polling/WS).
- **P2** `.env.example` blank `OPENAI_MODEL=`/`OPENAI_IMAGE_MODEL=` override defaults to `""`.

## 9. Testing information

- Existing tests: `backend/tests/unit/test_router.py` (4), `backend/app/api/test_health.py` (1,
  outside configured `testpaths`). All 5 pass via `python -m pytest`.
- No frontend tests; no integration/e2e tests (dirs are `.gitkeep`). CI does nothing.
- Runtime audit results (64 API checks + 13 UI checks): docs/TESTING_REPORT.md.

## 10. Important implementation details

- Brand context (company profile, voice, hashtags, topics to avoid) is hardcoded in
  `InMemoryStore.__init__` and served at `GET /api/memory/company`.
- Content agent pulls the *latest* research report (any topic) + keyword-matched memories
  into its prompt; it saves a `past_post` memory after each post.
- NL creative command always targets the most recently created post (`executor.py:273`).
- Publishing guard: post must be `APPROVED` and lack `linkedin_post_id` (route + agent).
- Real LinkedIn publishing is text-only (`publish_image` raises NotImplementedError);
  no OAuth flow exists although `.env.example` has a redirect URI.
- Default OpenAI model names come from `config.py` (`openai_model`, `openai_image_model`);
  verify they are valid for the account before enabling real mode.

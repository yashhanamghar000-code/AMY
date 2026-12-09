# Development Guidelines

*Derived from the existing code (commit `f44565d`). Follow existing patterns; this repository
is shared with another developer.*

## Git workflow

- History: a single commit (`f44565d "Initial CTons AMY AI agent system"`) on `main`, by the
  original author. No branching convention or PR template exists yet.
- Do not commit or push without explicit permission. Do not rewrite history.
- Prefer a feature branch per change once permitted; keep commits focused.
- Never commit `.env`, `venv/`, `node_modules/`, `storage/` (all ignored). Note `.venv/` is
  *not* ignored — use `venv/`.
- `frontend/tsconfig.tsbuildinfo` is tracked; discard incidental changes from `npm run build`
  unless intentionally updating it.

## Backend conventions (Python 3.12, FastAPI)

- **Package layout:** `app/api/routes/<domain>.py` → `app/orchestrator` → `app/agents/<name>_agent/`
  (`agent.py`, `prompts.py`, `schemas.py`, `__init__.py` re-export) → `app/providers/<vendor>/`
  (ABC `client.py`, mock + real implementation, `factory.py`) → `app/services/`.
- **Routers:** `router = APIRouter(prefix="/<domain>", tags=["<Domain>"])`; registered in
  `main.py` with `prefix="/api"` (also add to `api/routes/__init__.py`).
- **Responses:** return `{"success": True, "data": ...}`. Existing routes raise `HTTPException`
  for errors; `AMYException` subclasses exist in `middleware/error_handler.py` for the envelope
  format — when adding new code, prefer them (and be consistent within a file).
- **Validation:** typed Pydantic request models exist only for `/api/tasks`; elsewhere
  `payload: dict` + `str(payload.get("x", "")).strip()` + `HTTPException(400)`. New endpoints
  should use Pydantic models, but don't convert existing ones without being asked.
- **Agents:** subclass `BaseAgent`; set `name`, `display_name`, `version`, `capabilities`; in
  `run()` set `self.status`, branch on `get_settings().mock_mode`, return
  `{"agent","task_id","status","duration_ms","result"}`; catch → `self.status="FAILED"`,
  `logger.exception`, re-raise. Register in `AGENT_CLASSES` (`orchestrator/agent_manager.py`),
  `AGENT_DEFINITIONS` (`agents/agent_registry.py`), `TaskExecutor._build_plan`, and
  `CommandRouter` patterns (+ unit test).
- **OpenAI structured output:** define a strict JSON schema dict (`additionalProperties: False`,
  every property listed in `required`) mirrored by a Pydantic model; call
  `OpenAIProvider.generate_json(...)`; validate with `Model.model_validate(response["data"])`.
  Keep all OpenAI SDK usage inside `app/providers/openai/`.
- **Storage:** use the global `store` from `app/services/in_memory_store.py` (until DB work lands).
- **Style:** highly vertical formatting (one argument per line, parenthesised expressions,
  `# ---` / `# ===` section banners). ruff config: line length 88, rules E/F/I. The codebase
  currently has 48 ruff findings — fix only in lines you touch; do not run `ruff --fix` repo-wide.
- **Naming:** snake_case modules/functions, PascalCase classes, UPPERCASE status strings,
  `*_SCHEMA` constants, `SYSTEM_PROMPT` per agent.
- **Logging:** `logger = logging.getLogger(__name__)`; never log secrets or full tokens.

## Frontend conventions (React 19 + TS)

- Function components with hooks; strict TypeScript; plain CSS classes in kebab-case in
  `src/styles.css` (dark theme CSS variables). No CSS framework in use.
- API calls via `fetch("/api/...")` relative URLs (Vite proxy). Placeholder folders
  (`services/api`, `hooks`, `stores`, `types`, `components`, `pages`) indicate the intended
  structure for splitting `App.tsx`; when extracting, use the `.ts/.tsx` files and decide with the
  team what to do with the duplicate `.js` placeholders.
- Keep the visual design unless a redesign is requested.

## Rules for every change

1. Read the relevant code first; follow the patterns above.
2. Minimal, scoped diffs; no unrelated refactors; no new dependencies without approval.
3. Keep `MOCK_MODE=true` locally; never test real LinkedIn publishing without explicit approval.
4. No destructive database commands without approval.
5. Run before reporting done:
   - `cd backend && venv/bin/python -m pytest tests app/api/test_health.py`
   - `cd frontend && npx tsc --noEmit -p .`
   - for API/agent changes: start uvicorn and exercise the endpoint (or add an
     `httpx.ASGITransport` test like `app/api/test_health.py`).
6. Report files changed, behaviour impact, and test results (including failures).
7. Update `CLAUDE.md` / these docs when architecture or commands change.

## Testing requirements

- New backend behaviour → pytest test under `backend/tests/` (unit for pure logic such as
  `CommandRouter`; API tests with `httpx.AsyncClient(transport=ASGITransport(app=app))`).
- Async tests work out of the box (`asyncio_mode = "auto"`).
- Bug fixes should include a regression test reproducing the failing case from
  `docs/TESTING_REPORT.md`.

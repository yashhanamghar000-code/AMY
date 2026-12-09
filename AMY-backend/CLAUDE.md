# CLAUDE.md — AMY-backend

FastAPI backend for AMY. Python ≥ 3.12. Design: `../AMY-A&D/architecture/LLD/LLD.md`.

## Commands (run from `AMY-backend/`)

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements/dev.txt
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload   # /docs
.venv/bin/python -m pytest -q          # all tests (offline, mock mode forced by tests/conftest.py)
.venv/bin/ruff check app/ai app/core app/repositories app/api/v1/router.py app/main.py tests scripts
python seed.py                         # needs DATABASE_URL to a pgvector Postgres; creates tables + agents
```

Never run `scripts/database/reset_database.py` without the owner's explicit
approval (it drops every table; it also requires `--confirm-destroy-all-data`).

## Layout (`app/`)

| Package | Rule |
|---|---|
| `core/` | config (`Settings`), security (client header, WS origin), exceptions, logging |
| `api/v1/endpoints/` | thin HTTP handlers; register new routers in `api/v1/router.py` |
| `api/websocket.py` | `/ws` event bus (`manager.broadcast`) |
| `orchestrator/` | `CommandRouter` (regex intents), `TaskExecutor`, `TaskManager` (job registry/cancel) |
| `agents/<name>_agent/` | `agent.py` (mock + real branch), `schemas.py`, `prompts.py` |
| `ai/` | **only place for AI vendor code** — see below |
| `integrations/` | LinkedIn, web search (search goes through `ai`), voice placeholders |
| `repositories/` | `in_memory_store.store` (all runtime data), `company_profile.py` |
| `services/` | approval, memory search, (placeholders) |
| `scheduler/` | timed publishing |
| `models/`, `database/` | SQLAlchemy schema (not used at runtime yet) |

## AI layer contract

```python
from app.ai.manager import get_ai_manager
ai = get_ai_manager()
resp = await ai.generate_json(instructions=..., input_text=..., schema_name="x",
                              schema=STRICT_SCHEMA, use_web_search=False)
resp.data   # dict   (resp["data"] also works for old call sites)
resp.text   # str
await ai.generate_image(prompt=..., output_path=path)   # -> ImageResult(file_path, mime_type)
```

* Provider by env: `AI_PROVIDER=claude|openai|gemini|mock` (`bedrock` = planned, raises),
  `AI_IMAGE_PROVIDER=mock|openai`. Default text model for Claude: `CLAUDE_MODEL=claude-opus-5-5`.
* New provider: subclass `AIProvider` in `ai/providers/`, add a builder to `TEXT_PROVIDERS`
  in `ai/factory.py`, add tests in `tests/unit/ai/`. No agent changes.
* Errors: raise/propagate `app.ai.exceptions.*`; messages must not name the vendor.
* Never log prompts, model output or keys; log metadata only.
* Strict JSON schemas: `additionalProperties: false`, every property in `required`.

## Conventions
* Response envelope `{"success": true, "data": ...}`; errors via `AMYException` subclasses.
* Status strings UPPERCASE (`DRAFT`, `COMPLETED`); ids `str(uuid4())`; times `time.time()`.
* Match the existing vertical formatting in touched files; don't mass-reformat untouched modules.
* Background work: `asyncio.create_task(...)` **and** `task_manager.register_job(task_id, job)`.
* State-changing endpoints are protected by `ClientHeaderMiddleware` automatically.

## Adding an agent
1. `agents/<x>_agent/{agent.py,schemas.py,prompts.py}` subclassing `BaseAgent`.
2. Register in `orchestrator/agent_manager.py`, `agents/agent_registry.py`,
   `TaskExecutor._build_plan`, and a `CommandRouter` pattern (+ router test).
3. Mock branch with deterministic output; real branch via `get_ai_manager()`.

## Known gaps
In-memory persistence; no auth; NL publish needs a post id; competitor/keyword
results not stored; placeholder modules in `tools/`, `security/`, `voice/`,
`schemas/<domain>.py`, some `services/*`. See `../AMY-A&D/development-plans/MIGRATION_PROGRESS.md`.

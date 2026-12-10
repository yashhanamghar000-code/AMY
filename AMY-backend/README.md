# AMY-backend

FastAPI service that runs AMY's command routing, agents, approval workflow,
scheduler and the provider-independent AI layer.

## Setup

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements/dev.txt      # Windows: .\.venv\Scripts\python.exe -m pip install -r requirements\dev.txt
cp .env.example .env                                # optional; defaults run in mock mode
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

* API: http://127.0.0.1:8000/api/v1 · OpenAPI UI: http://127.0.0.1:8000/docs
* WebSocket events: `ws://127.0.0.1:8000/ws`
* State-changing requests need the header `X-AMY-Client: <name>`:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/amy/command \
  -H 'Content-Type: application/json' -H 'X-AMY-Client: curl' \
  -d '{"message":"Research AI agent trends"}'
```

## AI providers

| `AI_PROVIDER` | Needs | Status |
|---|---|---|
| `mock` | nothing | verified |
| `claude` (default) | `ANTHROPIC_API_KEY` | implemented; request shape unit-tested; live call not yet verified |
| `openai` | `OPENAI_API_KEY` | original implementation behind new interface; live not verified |
| `gemini` | `GEMINI_API_KEY`, `GEMINI_MODEL`, `pip install -r requirements/gemini.txt` | implemented, not verified |
| `bedrock` | — | **planned, not implemented** |

With `MOCK_MODE=true` (default) agents never call any provider.
Images: `AI_IMAGE_PROVIDER=mock` (SVG) or `openai`.

## Tests and lint

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check app tests scripts seed.py alembic
# optional: run the suite against PostgreSQL (throw-away database!)
AMY_TEST_DATABASE_URL=postgresql://user@localhost:5432/amy_test .venv/bin/python -m pytest -q
```

## Database, accounts and workers

* Local dev: no setup — SQLite file `storage/amy.db`, tables created on start.
  Open the app, **sign up** (creates your company workspace) and finish onboarding.
  `python seed.py` creates a demo login (`demo@amy.local`, dev only).
* PostgreSQL: set `DATABASE_URL=postgresql://…`, run `alembic upgrade head`
  (set `DB_AUTO_CREATE=false` in stage/prod).
* Scalable mode: `QUEUE_BACKEND=redis`, `REDIS_URL=redis://…`, then run the API
  and one or more workers: `python -m app.worker`.
* Outside development `SECRET_KEY` (32+ random characters) is required.
* `scripts/database/reset_database.py` is destructive and guarded
  (`--confirm-destroy-all-data`, refuses stage/prod).

## Layout

See `CLAUDE.md` and `../AMY-A&D/architecture/LLD/LLD.md`.

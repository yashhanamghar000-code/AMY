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
.venv/bin/ruff check app/ai app/core app/repositories app/api/v1/router.py app/main.py tests scripts
```

## Database (prepared, not used at runtime yet)

`DATABASE_URL=... python seed.py` creates the 24 tables (needs the pgvector
image) and seeds agents. `scripts/database/reset_database.py` is destructive and
guarded (`--confirm-destroy-all-data`, refuses stage/prod).

## Layout

See `CLAUDE.md` and `../AMY-A&D/architecture/LLD/LLD.md`.

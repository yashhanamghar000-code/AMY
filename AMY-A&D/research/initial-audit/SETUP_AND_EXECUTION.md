# Setup and Execution

*Commands below were executed successfully on 2026-12-09 (Linux, Python 3.12.x, Node 22,
npm 10). The project targets Windows (`scripts/*.bat`, `.ps1`) but those scripts are
placeholders; equivalent PowerShell commands are given.*

## Prerequisites

| Tool | Required | Why |
|---|---|---|
| Python | ≥ 3.12 (`backend/pyproject.toml`) | backend |
| Node.js + npm | Node 20+ recommended (verified on 22) | frontend (Vite 6, React 19) |
| Docker | optional | PostgreSQL+pgvector container — **not needed** to run the app today |
| OpenAI API key | only for `MOCK_MODE=false` | research/content/creative/search |
| LinkedIn access token + author URN + API version | only for real publishing | LinkedIn agent |

Ports: backend `8000`, frontend `5173`, Postgres `5432` (optional).

## 1. Backend

```bash
cd backend
python3.12 -m venv venv            # use "venv" — ".venv" is NOT git-ignored
venv/bin/pip install -r requirements.txt -r requirements-dev.txt
venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```
PowerShell:
```powershell
cd backend
py -3.12 -m venv venv
venv\Scripts\pip install -r requirements.txt -r requirements-dev.txt
venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Expected log: `CTons AMY started.` / `Mock mode: True` / `Registered agents: 7`.
Check: `http://127.0.0.1:8000/api/health`, Swagger at `http://127.0.0.1:8000/docs`.
Uvicorn must be started from `backend/` (imports are `app.*`).

## 2. Frontend

```bash
cd frontend
npm ci
npm run dev            # http://127.0.0.1:5173 — /api proxied to 127.0.0.1:8000
```

## 3. Environment configuration

- No `.env` is needed for mock mode (defaults in `backend/app/config.py`).
- The backend reads **`<repo-root>/.env`** (not `backend/.env`).
- Start from `.env.example`, but **delete or fill** the blank lines `OPENAI_MODEL=`,
  `OPENAI_REASONING_MODEL=`, `OPENAI_IMAGE_MODEL=` — a blank value overrides the code default
  with an empty string and real-mode OpenAI calls will fail.
- `STORAGE_PATH=storage` in `.env.example` is relative to the directory uvicorn is started from
  (`backend/storage`), whereas the code default is `<repo-root>/storage`.
- Real mode: `MOCK_MODE=false` + `OPENAI_API_KEY`. Real LinkedIn publishing additionally needs
  `LINKEDIN_ACCESS_TOKEN`, `LINKEDIN_AUTHOR_URN` (e.g. `urn:li:organization:...`) and
  `LINKEDIN_API_VERSION` (format `YYYYMM`). There is no OAuth flow; `LINKEDIN_CLIENT_ID/SECRET/
  REDIRECT_URI` are unused. **Setting `MOCK_MODE=false` with a real token makes publishing live —
  see SECURITY_AUDIT.md before doing so.**
- Never commit `.env` (ignored by `.gitignore`).

## 4. Database (optional, currently non-functional)

```bash
docker compose up -d postgres      # pgvector/pgvector:pg17 on :5432
```
Then `alembic upgrade head` / `python seed.py` **fail** (see DATABASE_DOCUMENTATION.md DB-1…DB-5).
Do not run `scripts/database/reset_database.py` (drops all tables; also broken imports).

## 5. Tests, lint, type-check, build

```bash
cd backend
venv/bin/python -m pytest tests app/api/test_health.py   # 5 passed
venv/bin/ruff check .                                    # 48 findings (pre-existing)
venv/bin/mypy app                                        # 13 errors (pre-existing)
cd ../frontend
npx tsc --noEmit -p .                                    # passes
npm run build                                            # passes; rewrites tracked tsconfig.tsbuildinfo
```

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `pytest` → `ModuleNotFoundError: No module named 'app'` | `pyproject.toml` has no `pythonpath`, no conftest | run `python -m pytest` from `backend/` |
| `ImportError: cannot import name 'Agent' from 'app.models.agent'` | DB-1 | known bug; avoid DB code paths |
| `requires that the Python 'greenlet' library is installed` | SQLAlchemy 2.1 without `[asyncio]` extra | known; `pip install greenlet` locally if exploring the DB layer |
| UI says "couldn't reach the AMY backend" | backend not on 127.0.0.1:8000, or any non-2xx | start uvicorn; check its log |
| UI stuck on "WORKING" | by design today — UI never polls | check `GET /api/tasks/{id}` |
| Real mode task FAILED `OPENAI_API_KEY is not configured.` | missing key | set in `.env` |
| `/api/linkedin/account` 500 in real mode | no `LINKEDIN_ACCESS_TOKEN` | set token or use mock mode |
| Scheduled post ends FAILED "Only APPROVED posts can be published." | TD-02 bug | publish directly via `/api/linkedin/publish/{id}` |
| `npm run build` dirties git | `tsc -b` writes tracked `tsconfig.tsbuildinfo` | `git checkout frontend/tsconfig.tsbuildinfo` or use `npx tsc --noEmit` |

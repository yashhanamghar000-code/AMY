# CLAUDE.md — AMI / AMY (repository root)

AMY is a multi-company (multi-tenant) AI LinkedIn marketing app: each company is a
workspace with its own team, brand profile, LinkedIn connection and data.
Natural-language commands → specialist agents (research, competitor, keyword,
content, creative, LinkedIn) → human approval → publish/schedule.
Never hardcode a company: brand data comes from the workspace's profile.

## Layout (one Git repo, no nested repos)

| Folder | What | Its guide |
|---|---|---|
| `AMY-backend/` | FastAPI API, agents, AI provider layer | `AMY-backend/CLAUDE.md` |
| `AMY-frontend/` | React 19 + TS + Vite command center | `AMY-frontend/CLAUDE.md` |
| `AMY-Deployment/` | Docker, compose, nginx, Jenkins, environments | `AMY-Deployment/CLAUDE.md` |
| `AMY-A&D/` | Analysis & design: audit, HLD/LLD, ADRs, plans | `AMY-A&D/CLAUDE.md` |
| `AMY-website/` | Static marketing site (aamy.online), links to app.aamy.online | `AMY-website/README.md` |
| `.github/workflows/` | CI (must stay at root) | — |

Quote `"AMY-A&D"` in shell commands (`&`).

## Golden rules

1. **Don't break the running app.** After any change run backend tests
   (`cd AMY-backend && python -m pytest -q`) and frontend checks
   (`cd AMY-frontend && npm run typecheck && npm test && npm run build`).
2. **Secrets:** never in code, docs, Dockerfiles, Jenkinsfile, `VITE_*` vars or
   logs. Only `.env` (gitignored), container env, Jenkins credentials.
   Templates (`.env.example`) contain placeholders only.
3. **AI stays server-side.** Business code uses `app.ai.manager.get_ai_manager()`;
   provider code only in `app/ai/providers/`. Default is local: Ollama (text) +
   ComfyUI/SDXL (images), no paid API, **never a paid fallback** (ADR-012).
   Only admins may see model names/GPU memory (`/models/status`); never send
   service URLs, ports or paths to the frontend.
4. **No destructive actions without explicit owner approval:** DB reset/drop,
   migration rollback, deleting branches (esp. `main`), force-push, history
   rewrite, production deploys, credential changes.
5. **Git:** work on `dev` or `feature/*`; flow `feature → dev → stage → prod`.
   Commit/push only when the owner asks. Preserve the original author's history.
6. Don't claim something works unless it was run. Bedrock is **not** implemented.
7. Keep docs current: update `AMY-A&D/development-plans/MIGRATION_PROGRESS.md`
   and the relevant HLD/LLD/ADR when architecture changes.

## Quick start (mock mode, no keys needed)

```bash
cd AMY-backend && python3.12 -m venv .venv && .venv/bin/pip install -r requirements/dev.txt
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
cd AMY-frontend && npm ci && npm run dev          # http://127.0.0.1:5173
# or everything in Docker:
docker compose -f AMY-Deployment/docker/docker-compose.yml up --build   # http://localhost:8080
```

## Key facts
* API: `/api/v1/*` (legacy `/api/*` alias hidden), WebSocket `/ws`, docs `/docs`.
* Writes need header `X-AMY-Client`; requests need a session and pick the
  workspace with `X-AMY-Workspace` (the frontend client adds all of this).
* Data: SQLite (dev) / PostgreSQL via `DATABASE_URL`; Alembic migrations; every
  tenant row has `workspace_id` (ADR-008). Jobs: in-process or Redis + worker (ADR-010).
* `MOCK_MODE=true` by default: no external calls. Real models: `AMY-Deployment/docs/LOCAL_AI_SETUP.md`;
  check them with `python -m scripts.check_local_ai` (AMY-backend, on the GPU machine).

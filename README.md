# AMY — AI LinkedIn marketing team for every company

AMY helps any company run its LinkedIn marketing with AI agents. A company signs
up, describes itself once, invites its team and connects its own LinkedIn
account. Then you type (or say) what you want ("Research AI agent trends", "Write a LinkedIn post about automation");
AMY routes it to specialist agents (research, competitor, keyword, content,
creative, LinkedIn), keeps a human approval step, and publishes or schedules
on LinkedIn.

> Status: v0.3.0, multi-company. Each company is a separate **workspace**
> (posts, brand profile, LinkedIn, team, usage). Data is stored in a database
> (SQLite locally, PostgreSQL in Docker/stage/prod). Mock mode (default) runs
> fully offline. Real AI runs **locally on your GPU** (Ollama for text, ComfyUI
> for images): no AI API keys, no per-call cost. LinkedIn needs your app's keys.

## Features

* Accounts (e-mail/password, optional Google), company workspaces, roles
  (owner, admin, editor, viewer), team invitations, audit log.
* Onboarding wizard: company, audience, brand voice, content pillars.
* Command center with six agents; Posts (edit, review, approve, image, publish,
  schedule); Calendar; Settings (profile, LinkedIn, team, plan & usage).
* **Create** page: research a topic on the web → LinkedIn post → branded poster
  (4 layouts, LinkedIn sizes, PNG/JPG/SVG), with live progress and editing.
* Local AI models with a status page; see `AMY-Deployment/docs/LOCAL_AI_SETUP.md`.
* Plans with usage limits; Stripe subscriptions (optional).
* Scales out: stateless API + Redis queue + worker processes.

## Repository layout

```
AMI/  (this repository)
├── AMY-backend/      FastAPI API, agents, provider-independent AI layer
├── AMY-frontend/     React + TypeScript command center
├── AMY-Deployment/   Docker, docker compose, nginx, Caddy, Jenkins, environments
├── AMY-website/      Static marketing site for aamy.online (login → app.aamy.online)
├── AMY-A&D/          Analysis & design: audit, HLD/LLD, ADRs, plans
└── .github/          CI workflows
```

Each folder has its own `README.md` and `CLAUDE.md`.

## Run it

### Option A — Docker (everything)

```bash
docker compose -f AMY-Deployment/docker/docker-compose.yml up --build
```

Open http://localhost:8080 and create an account.

### Option B — local dev (Windows PowerShell)

```powershell
cd AMY-backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements\dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
cd AMY-frontend
npm ci
npm run dev
```

Open http://127.0.0.1:5173, click **Create an account**, and finish the
onboarding (API docs: http://127.0.0.1:8000/docs).
Leave `DATABASE_URL=` blank in `AMY-backend\.env` to use the local SQLite
file. On Windows, a PostgreSQL `DATABASE_URL` needs uvicorn started with
`--reload` (uvicorn's default Windows event loop is not supported by the async
PostgreSQL driver).
Shortcut: `AMY-Deployment\scripts\windows\setup.bat`, then `start_amy.bat`.

### Option B — local dev (macOS/Linux)

```bash
cd AMY-backend && python3.12 -m venv .venv && .venv/bin/pip install -r requirements/dev.txt
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```bash
cd AMY-frontend && npm ci && npm run dev
```

## Configuration

Copy `AMY-backend/.env.example` to `AMY-backend/.env`. Keep `MOCK_MODE=true`
to run without keys (LinkedIn then uses a demo connection and nothing is
really posted). Outside development set `SECRET_KEY`. Each company connects
LinkedIn through the app (needs `LINKEDIN_CLIENT_ID/SECRET` for your LinkedIn app). For real AI install the two local
models ([LOCAL_AI_SETUP.md](AMY-Deployment/docs/LOCAL_AI_SETUP.md)) and set
`MOCK_MODE=false` (`AI_PROVIDER=ollama`, `AI_IMAGE_PROVIDER=comfyui` are the
defaults). `AI_PROVIDER=claude` + `ANTHROPIC_API_KEY` is an optional hosted
alternative; AWS Bedrock is planned. Never commit `.env`.

## Branches

`feature/*` → `dev` → `stage` → `prod` (default). Jenkins deploys `dev`/`stage`
automatically and `prod` after manual approval. See
`AMY-Deployment/deployment-docs/BRANCHING_STRATEGY.md`.

## Tests

```bash
cd AMY-backend && .venv/bin/python -m pytest -q
```

```bash
cd AMY-frontend && npm run typecheck && npm test && npm run build
```

## Documentation

Start with `AMY-A&D/README.md`: the audit, HLD, LLD, ADRs, API design, and
migration map and progress.

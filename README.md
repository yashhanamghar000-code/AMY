# AMY — CTons AI LinkedIn Manager

AMY is an AI marketing operator for CTons Solutions. You type (or say) what you
want ("Research AI agent trends", "Write a LinkedIn post about automation");
AMY routes it to specialist agents (research, competitor, keyword, content,
creative, LinkedIn), keeps a human approval step, and publishes or schedules
on LinkedIn.

> Status: working prototype. Mock mode (default) runs fully offline. Real AI
> (Claude by default) and LinkedIn need keys. Data is kept in memory for now.

## Repository layout

```
AMI/  (this repository)
├── AMY-backend/      FastAPI API, agents, provider-independent AI layer
├── AMY-frontend/     React + TypeScript command center
├── AMY-Deployment/   Docker, docker compose, nginx, Jenkins, environments
├── AMY-A&D/          Analysis & design: audit, HLD/LLD, ADRs, plans
└── .github/          CI workflows
```

Each folder has its own `README.md` and `CLAUDE.md`.

## Run it

### Option A — Docker (everything)

```bash
docker compose -f AMY-Deployment/docker/docker-compose.yml up --build
```

Open http://localhost:8080.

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

Open http://127.0.0.1:5173 (API docs: http://127.0.0.1:8000/docs).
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
to run without keys. For real AI set `MOCK_MODE=false`, `AI_PROVIDER=claude`
and `ANTHROPIC_API_KEY`. `AI_PROVIDER` can also be `openai` or `gemini`;
AWS Bedrock is planned. Keys stay on the server, and users never see which
provider is used. Never commit `.env`.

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

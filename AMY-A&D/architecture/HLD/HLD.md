# AMY — High-Level Design (HLD)

Status: reflects branch `dev`, v0.3.0 multi-company release (2026-12-10).
Companion: [LLD](../LLD/LLD.md) · [ADRs](../architecture-decisions/README.md) · [Deployment](../../deployment/DEPLOYMENT_ARCHITECTURE.md)

## 1. Purpose and scope

AMY is an AI LinkedIn marketing team for **any company**. A company signs up,
describes itself once (onboarding), invites its team and connects its own
LinkedIn account. Team members give natural-language commands; specialist
agents research, analyse competitors and keywords, draft posts and create
visuals; after explicit human approval AMY publishes now or at a scheduled time.

Each company is a **workspace**: its posts, brand profile, LinkedIn account,
team, usage and audit log are invisible to every other workspace.

Out of scope today: LinkedIn analytics ingestion, wake-word/voice backend,
Bedrock provider (planned).

## 2. Users and actors

| Actor | Interaction |
|---|---|
| Owner / admin | Sign up, onboarding, team, LinkedIn connection, approve/publish/schedule, plan |
| Editor | Run agents, write and edit posts, send for review |
| Viewer | Read only |
| Local AI models (Ollama: content; ComfyUI/SDXL: images); Claude optional | Server-side generation on the company's own GPU |
| Public web (search engine + pages) | Research sources |
| LinkedIn API | OAuth per workspace; publishing |
| Google (optional) | Sign-in |
| Stripe (optional) | Subscriptions |
| SMTP (optional) | Invitation e-mails |

## 3. System context

```mermaid
flowchart LR
  user([Company team]) -->|HTTPS| fe[AMY Frontend<br/>React SPA via nginx]
  fe -->|/api/v1 REST + /ws| api[AMY API<br/>FastAPI, N replicas]
  api --> db[(PostgreSQL)]
  api --> rd[(Redis<br/>queue, events, rate limits)]
  wk[AMY Worker<br/>agents + scheduler, N replicas] --> rd
  wk --> db
  wk -->|AI layer| ai[(Local models on GPU<br/>Ollama: content · ComfyUI: images)]
  wk -->|research| web[(Public web<br/>search + pages)]
  wk -->|REST| li[(LinkedIn API)]
  api -->|OAuth| li
  api -.->|optional| st[(Stripe)]
  api -.->|optional| sm[(SMTP)]
  wk -.->|optional| s3[(S3 storage)]
```

## 4. Containers

```mermaid
flowchart TB
  subgraph FE["frontend: nginx-unprivileged :8080"]
    SPA[SPA: login, onboarding, command center, posts, calendar, settings]
    RP[Reverse proxy /api, /ws]
  end
  subgraph API["backend: uvicorn :8000"]
    AUTH[Auth: sessions, roles, invitations]
    EP[Endpoints /api/v1]
    WS[WebSocket per workspace]
    BILL[Plans, usage, Stripe webhook]
  end
  subgraph WK["worker: python -m app.worker"]
    Q[Job consumer]
    EX[Executor + agents]
    SCH[Scheduler: atomic claim of due posts]
  end
  PG[(postgres)]
  RD[(redis)]
  SPA --> RP --> EP
  EP --> AUTH
  EP -->|enqueue| RD
  RD -->|jobs| Q --> EX
  EX -->|events| RD -->|relay| WS
  EP --> PG
  EX --> PG
  SCH --> PG
```

Local development can run everything in one process (`QUEUE_BACKEND=inprocess`,
SQLite) with no extra services.

## 5. Key flows

### 5.1 New company

Sign up (creates user + workspace + owner membership) → onboarding wizard
(company, audience & voice, content) → connect LinkedIn (OAuth; demo
connection in mock mode) → invite team (link or e-mail).

### 5.2 Command → post → publish

```mermaid
sequenceDiagram
  participant U as Editor (UI)
  participant API as API
  participant R as Redis
  participant W as Worker
  participant DB as PostgreSQL
  U->>API: POST /amy/command (cookie, X-AMY-Workspace)
  API->>API: auth + role + usage limit
  API->>DB: task (workspace_id)
  API->>R: enqueue job
  API-->>U: task_id
  R->>W: job
  W->>DB: run agent with the workspace's profile, store post DRAFT
  W->>R: event task.completed
  R-->>API: relay
  API-->>U: WebSocket event (only this workspace)
  U->>API: approve (admin) → publish now / schedule
  W->>DB: scheduler claims due post once → publish to the workspace's LinkedIn
```

### 5.3 Research → post → poster (Create page)

```mermaid
sequenceDiagram
  participant U as Editor (Create page)
  participant API as API
  participant W as Worker
  participant WEB as Web
  participant LLM as Content model (Ollama)
  participant IMG as Image model (ComfyUI)
  U->>API: POST /creative/campaigns (topic, URLs, size, layout, style)
  API-->>U: task_id (progress over WebSocket)
  W->>WEB: search + read top pages / company site (public URLs only)
  W->>LLM: analyse sources → research (only fetched sources kept)
  W->>LLM: write post in the brand voice
  W->>LLM: poster headline, subtitle, button, image brief
  W->>W: GPU manager unloads the content model
  W->>IMG: SDXL-Lightning background at the ratio's size
  W->>W: compose poster (brand colours, logo, text) → PNG, JPG, SVG
  U->>API: edit text / layout / size → re-render (no new image)
```

### 5.4 Content lifecycle

`DRAFT → REVIEW → APPROVED → (SCHEDULED →) PUBLISHING → PUBLISHED`.
"Request changes" sends a post back to `DRAFT` with a note. Editing an approved
post returns it to `DRAFT` (re-approval needed).

## 6. Multi-tenancy, security, AI independence

* Tenancy: every row has `workspace_id`; data access goes through
  `WorkspaceStore` bound to the request's workspace ([ADR-008](../architecture-decisions/ADR-008-multi-tenant-workspaces.md)).
* Access: HttpOnly session cookie, roles and capabilities, invitations, audit
  log, rate limits; CSRF header + WS origin check kept ([ADR-009](../architecture-decisions/ADR-009-accounts-sessions-roles.md)).
* AI: business code calls only `AIManager`; the provider is configuration
  ([ADR-002](../architecture-decisions/ADR-002-provider-independent-ai-layer.md)).
  Default is fully local — Ollama for text, ComfyUI/SDXL for images, no API keys,
  no paid fallback ([ADR-012](../architecture-decisions/ADR-012-local-ai-models.md)).
  Users see model availability; only admins see model names and GPU memory.
* Plans and usage limits protect AI spend ([ADR-011](../architecture-decisions/ADR-011-plans-usage-billing.md)).

## 7. Quality attributes

| Attribute | Approach | Level |
|---|---|---|
| Scalability | Stateless API + workers, Redis queue/events, shared PostgreSQL, S3 option | Verified locally with API + separate worker |
| Security | Sessions, roles, tenant isolation, encrypted LinkedIn tokens, audit log, rate limits, non-root containers | Covered by tests |
| Reliability | Persistent DB, atomic schedule claim, guarded status transitions | Verified (tests + e2e) |
| Observability | Structured logs, `/metrics` (Prometheus), health checks DB/Redis | Metrics stack not deployed |
| Testability | Mock mode; 139 backend tests (SQLite and PostgreSQL; fake Ollama/ComfyUI servers), 36 frontend tests, Playwright walkthrough; opt-in live model tests | Real inference: owner's GPU |

## 8. Known limitations / next steps

1. Live verification: local models on the owner's GPU (`scripts/check_local_ai.py`), LinkedIn OAuth, Google sign-in, Stripe, SMTP, S3.
   One GPU job at a time per worker process.
2. LinkedIn analytics ingestion and a real analytics dashboard.
3. Bedrock provider (planned; not implemented).
4. Database row-level security as defence in depth.
5. Remove the hidden legacy `/api` alias.

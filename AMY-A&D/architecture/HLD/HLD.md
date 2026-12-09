# AMY — High-Level Design (HLD)

Status: reflects branch `dev` after the restructuring (2026-12-09).
Companion: [LLD](../LLD/LLD.md) · [ADRs](../architecture-decisions/README.md) · [Deployment](../../deployment/DEPLOYMENT_ARCHITECTURE.md)

## 1. Purpose and scope

AMY ("CTons AMY") is an AI marketing operator for CTons Solutions. A single
operator gives natural-language (typed or spoken) commands; AMY routes them to
specialist agents that research, analyse competitors and keywords, draft
LinkedIn posts, create visuals, and—after explicit human approval—publish or
schedule posts on LinkedIn.

Out of scope today: multi-user accounts, analytics ingestion, wake-word/voice
backend, persistent storage (planned).

## 2. Users and actors

| Actor | Interaction |
|---|---|
| Operator (marketing owner) | Browser UI: commands, follow task progress; API for review/approve/schedule |
| AI provider (Claude by default; OpenAI, Gemini optional; Bedrock planned) | Server-side text/JSON generation and web search — invisible to the user |
| Image provider (mock SVG or OpenAI Images) | Server-side visual generation |
| LinkedIn REST API | Publishing (real mode) |
| CI/CD (Jenkins, GitHub Actions) | Test, build, deploy |

## 3. System context

```mermaid
flowchart LR
  user([Operator]) -->|HTTPS| fe[AMY Frontend<br/>React SPA via nginx]
  fe -->|/api/v1 REST + /ws| be[AMY Backend<br/>FastAPI]
  be -->|AI layer| ai[(AI provider<br/>Claude / OpenAI / Gemini<br/>Bedrock planned)]
  be -->|Images| img[(Image provider)]
  be -->|REST| li[(LinkedIn API)]
  be -.->|planned| db[(PostgreSQL + pgvector)]
  ci[Jenkins / GitHub Actions] -->|build, test, deploy| be
  ci --> fe
```

## 4. Containers / major components

```mermaid
flowchart TB
  subgraph Browser
    UI[Command Center UI]
  end
  subgraph FE["frontend container: nginx-unprivileged :8080"]
    SPA[Static SPA]
    RP[Reverse proxy /api, /ws]
  end
  subgraph BE["backend container: uvicorn :8000, uid 10001"]
    API[API layer /api/v1]
    SEC[Security: client header, WS origin]
    ORCH[Orchestrator: router, executor, task manager]
    AG[Agents]
    SVC[Services: approval, memory, scheduler]
    AIL[AI layer: manager, factory, providers]
    INT[Integrations: LinkedIn, search]
    REPO[Repositories: in-memory store, company profile]
  end
  PG[(postgres: pgvector, not yet used at runtime)]
  UI --> SPA
  UI --> RP --> SEC --> API
  API --> ORCH --> AG
  API --> SVC
  AG --> AIL
  AG --> INT
  AG --> REPO
  SVC --> REPO
  INT --> AIL
  REPO -.-> PG
```

## 5. Key flows

### 5.1 Command → result

```mermaid
sequenceDiagram
  participant U as Operator (UI)
  participant API as /api/v1/amy/command
  participant R as CommandRouter
  participant X as TaskExecutor
  participant A as Agent
  participant AI as AIManager
  participant S as Store
  participant WS as /ws
  U->>API: POST {message} + X-AMY-Client
  API->>R: classify(message) → intent
  API->>S: create task
  API-->>U: {task_id, intent}
  API->>X: background job (registered for cancel)
  X->>A: run(task_id, input)
  A->>AI: generate_json(schema) (real mode)
  AI-->>A: normalized AIResponse
  A->>S: save research/post/asset
  X->>WS: task.started / task.completed
  WS-->>U: event → UI re-checks task
  U->>API: GET /tasks/{id} (poll fallback) → COMPLETED
```

### 5.2 Content lifecycle

`DRAFT → REVIEW → APPROVED → (SCHEDULED →) PUBLISHED`, with `FAILED` on
publish errors. Publishing requires `APPROVED` and no existing LinkedIn id.
The scheduler restores `APPROVED` right before publishing and when a schedule
is cancelled.

## 6. AI provider independence

* Business code calls only `app.ai.manager.AIManager`
  (`generate_text`, `generate_json`, `generate_image`).
* Provider chosen by configuration: `AI_PROVIDER=claude|openai|gemini|mock`
  (`bedrock` reserved; raises "not available yet"), `AI_IMAGE_PROVIDER=mock|openai`.
* Responses are normalized (`AIResponse`); errors are provider-neutral
  (`AI_TIMEOUT`, `AI_RATE_LIMITED`, `AI_NOT_CONFIGURED`, …) and never name the vendor.
* Keys live only in backend env; the frontend and API responses never reveal
  which provider is active (health reports `ai: mock|configured|not_configured`).

See [ADR-002](../architecture-decisions/ADR-002-provider-independent-ai-layer.md).

## 7. Quality attributes

| Attribute | Approach | Current level |
|---|---|---|
| Security | WS origin allow-list, `X-AMY-Client` CSRF header, non-root containers, secrets only in env/Jenkins credentials | No user auth yet (planned) |
| Reliability | AI timeouts + retries; task cancel; scheduler fixes; health checks | In-memory state lost on restart |
| Maintainability | Layered backend, feature-based frontend, typed API client, ADRs | Some legacy placeholders remain |
| Portability | Docker images + compose; env-driven config | Verified locally |
| Testability | Mock mode, mock AI provider, 37 backend + 11 frontend tests | Real providers untested without keys |
| Observability | Structured logs (no prompts/secrets), health endpoints | No metrics stack yet |

## 8. Environments and branches

`feature/* → dev → stage → prod`. Jenkins deploys `dev` and `stage`
automatically and `prod` only after manual approval. See
[deployment architecture](../../deployment/DEPLOYMENT_ARCHITECTURE.md).

## 9. Known limitations / next steps

1. Persistence: implement PostgreSQL repositories behind the store interface.
2. Authentication (S-2) before any shared deployment.
3. Bedrock provider (planned; not implemented).
4. UI for review/approve/schedule (API exists).
5. Real-provider verification with keys (Claude/OpenAI/Gemini).

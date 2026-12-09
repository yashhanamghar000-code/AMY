# Architecture — CTons AMY

*Every box below is backed by code at commit `f44565d`. Dashed = exists in repo but not wired
into the running system.*

## 1. High-level system architecture

```mermaid
flowchart LR
  subgraph Browser
    UI["React SPA<br/>frontend/src/App.tsx"]
    SR["Web Speech API<br/>(browser STT)"]
  end
  subgraph Vite["Vite dev server :5173"]
    PX["proxy /api → :8000"]
  end
  subgraph Backend["FastAPI :8000 (backend/app/main.py)"]
    RT["15 routers /api/*"]
    WS["/ws ConnectionManager"]
    ORCH["CommandRouter + TaskExecutor"]
    AG["Agents: research, competitor,<br/>keyword, content, creative, linkedin"]
    SCH["SchedulerService<br/>(asyncio tasks)"]
    ST[("InMemoryStore<br/>(process memory)")]
    FS[("storage/generated/images<br/>(disk)")]
  end
  OAI["OpenAI API<br/>Responses + Images"]
  LI["LinkedIn REST API"]
  PG[("PostgreSQL 17 + pgvector<br/>docker-compose")]

  SR --> UI
  UI -->|"POST /api/amy/command"| PX --> RT
  RT --> ORCH --> AG
  RT --> SCH --> AG
  AG --> ST
  AG --> FS
  ORCH --> WS
  AG -.->|"MOCK_MODE=false"| OAI
  AG -.->|"MOCK_MODE=false"| LI
  Backend -.->|"models + alembic exist,<br/>not used, currently broken"| PG
```

Key facts:
- The browser never connects to `/ws` today; WS events are emitted but unconsumed by the UI.
- `MOCK_MODE=true` (default) means **no external calls** at all.
- The database container (`docker-compose.yml`) is optional and unused by the running app.

## 2. Frontend architecture

```mermaid
flowchart TB
  main["main.tsx<br/>ReactDOM.createRoot + StrictMode"] --> App["App.tsx (single component)"]
  App --> state["useState: command, activeAgent, systemState,<br/>listening, activities, messages"]
  App --> detect["detectAgent() — local keyword guess"]
  App --> run["runCommand() → fetch POST /api/amy/command"]
  App --> voice["startVoice() → SpeechRecognition → runCommand()"]
  App --> view["Topbar · Agent sidebar · Agent world (orbit) ·<br/>Live activity · Chat panel · Bottom bar"]
  css["styles.css (868 lines, 2 media queries)"] --> view
```
No router, no global store, no API client module (the `services/`, `stores/`, `hooks/`,
`types/` folders contain only placeholder comments). Details: `docs/FRONTEND_DOCUMENTATION.md`.

## 3. Backend architecture

```mermaid
flowchart TB
  main["main.py"] --> cors["middleware/cors.py"]
  main --> eh["middleware/error_handler.py<br/>AMYException + catch-all 500"]
  main --> routers["api/routes/*"]
  main --> startup["startup: initialize_agents()<br/>registry → store.agents"]
  routers --> amy["amy.py"] --> cr["orchestrator/router.py<br/>CommandRouter"]
  amy --> ex["orchestrator/executor.py<br/>TaskExecutor"]
  ex --> am["orchestrator/agent_manager.py<br/>AGENT_CLASSES"]
  am --> agents["agents/*_agent/agent.py"]
  routers --> content["content.py"] --> agents
  content --> appr["services/approval_service.py"]
  routers --> creative["creative.py"] --> agents
  routers --> linkedin["linkedin.py"] --> agents
  routers --> cal["calendar.py"] --> sched["scheduler/service.py"] --> agents
  routers --> mem["memory.py"] --> ms["services/memory_service.py"]
  agents --> pf["providers/factory.py<br/>providers/linkedin/factory.py"]
  pf --> mock["Mock providers"]
  pf --> real["OpenAIProvider · OpenAIWebSearchProvider ·<br/>OpenAIImageProvider · RealLinkedInProvider"]
  agents --> store[("services/in_memory_store.py<br/>global store")]
  ex --> wsm["api/websocket.py manager.broadcast"]
  tm["orchestrator/task_manager.py"] --> store
```
Unwired code: `orchestrator/planner.py`, `workflow_engine.py`, `permissions.py`,
`execution_context.py`, `dependencies.py` (DI getters never used by routes),
`middleware/authentication.py` and `rate_limit.py` (defined, never registered), `database/*`,
`models/*`, `init_db.py`.

## 4. Database relationship diagram (models only — not deployed)

See `docs/DATABASE_DOCUMENTATION.md` for the full ER diagram and field lists. Summary:
`companies` is the hub (posts, competitors, keywords, hashtags, memories, research_reports,
content_pillars); `tasks` own `task_steps`, `agent_runs`, `agent_logs`, `tool_calls`; `posts` own
`post_variants`, `assets`, `scheduled_posts`. `agent_runs`/`agent_logs` reference an **`agents`
table that does not exist** (see TD-03).

## 5. Authentication flow

There is none. Every endpoint and the WebSocket are anonymous.

```mermaid
sequenceDiagram
  participant Any as Any client / any web origin
  participant API as FastAPI
  Any->>API: request (no credentials)
  Note over API: authentication_middleware is a no-op<br/>and is not even registered in main.py
  API-->>Any: 200 + data
```
LinkedIn "auth" is a static `LINKEDIN_ACCESS_TOKEN` from env (`providers/linkedin/factory.py:18-34`);
OAuth files (`providers/linkedin/oauth.py`) are placeholders.

## 6. Main user workflow (command → result)

```mermaid
sequenceDiagram
  participant U as Operator (App.tsx)
  participant A as POST /api/amy/command
  participant R as CommandRouter
  participant S as InMemoryStore
  participant E as TaskExecutor (bg)
  participant G as Agent
  participant W as /ws subscribers
  U->>A: {message}
  A->>R: classify(message)
  R-->>A: intent
  A->>S: create_task (CREATED)
  A->>W: task.created
  A-)E: asyncio.create_task(execute)
  A-->>U: {task_id, intent, status:"QUEUED"}
  E->>S: RUNNING
  E->>W: task.started, agent.started, agent.progress
  E->>G: run(task_id, input_data)
  G->>S: add_research / add_post / add_asset ...
  G-->>E: result
  E->>S: COMPLETED + result
  E->>W: agent.completed, task.completed
  Note over U: UI never polls /api/tasks nor listens on /ws
```

## 7. API request lifecycle

```mermaid
flowchart LR
  req["HTTP request"] --> cors["CORSMiddleware<br/>(origins from CORS_ORIGINS)"]
  cors --> route["APIRouter handler<br/>(payload: dict or Pydantic)"]
  route -->|"manual validation fails"| hx["HTTPException → {detail}"]
  route -->|"Pydantic validation fails"| v422["422 {detail:[...]}"]
  route -->|"AMYException (never raised today)"| amyx["{success:false,error}"]
  route -->|"unhandled Exception"| e500["500 {success:false,<br/>error:INTERNAL_ERROR}"]
  route -->|"ok"| ok["{success:true,data}"]
```

## 8. External integration flow

```mermaid
flowchart TB
  agent["Agent.run()"] --> mm{"settings.mock_mode?"}
  mm -->|true| mocks["Mock data in agent ·<br/>MockSearchProvider · MockLinkedInProvider ·<br/>SVG written to disk"]
  mm -->|false| key{"OPENAI_API_KEY set?"}
  key -->|no| fail["OpenAIConfigurationError → task FAILED"]
  key -->|yes| resp["client.responses.create(model, instructions, input,<br/>tools=[web_search]?, text.format=json_schema strict)"]
  resp --> parse["json.loads(output_text) → Pydantic model_validate"]
  agent -->|creative| img["client.images.generate(size=1024x1024)<br/>b64_json or URL → PNG file"]
  agent -->|linkedin| li{"LINKEDIN_ACCESS_TOKEN?"}
  li -->|no| lfail["RuntimeError: LinkedIn is not connected"]
  li -->|yes| lpost["GET /v2/userinfo (status)<br/>POST /rest/posts (Linkedin-Version header)<br/>id from x-restli-id"]
```

## 9. Deployment architecture (as it exists)

```mermaid
flowchart LR
  dev["Developer machine (Windows intended:<br/>scripts/*.bat, TIMEZONE=Asia/Kolkata)"]
  dev --> uv["uvicorn app.main:app :8000"]
  dev --> vite["vite dev :5173"]
  dev -.-> dc["docker compose up postgres<br/>(pgvector/pgvector:pg17, :5432)"]
```
There is **no** production deployment: Dockerfiles, CI workflows, start/stop/setup scripts are
one-line placeholders. The app is designed to run locally only.

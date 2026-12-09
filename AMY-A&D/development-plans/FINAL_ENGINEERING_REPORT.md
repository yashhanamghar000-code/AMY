# AMY restructuring: final engineering report

Date: 2026-12-09 · Branch: `dev` (local) · Commit `4b6b83d` on top of the original `f44565d`

Legend: ✅ completed and verified · 🟡 implemented, not verified · 🔶 partially implemented · ⛔ blocked · ⏳ planned

## 1. Original repository structure

Single commit `f44565d`, branch `main`. Top level:

* `backend/`: FastAPI, agents, OpenAI provider, in-memory store
* `frontend/`: a single large `App.tsx` plus 114 placeholder files
* `docker/` and `docker-compose.yml`
* `docs/`: placeholders
* `prompts/`, `database/`, `scripts/`, `tests/`
* `.env.example`, `PROJECT_STRUCTURE.md`, `README.md`

The full audit is in `../research/INITIAL_REPOSITORY_AUDIT.md`.

## 2. New repository structure

```
AMI/
├── AMY-backend/     app/{core,api/v1,ai,agents,orchestrator,integrations,repositories,scheduler,models,database,...}, tests/, requirements/, config/
├── AMY-frontend/    src/{app,features,components,services,store,contexts,hooks,types,config,...}, tests
├── AMY-Deployment/  docker/, nginx/, environments/{dev,stage,prod}, jenkins/, scripts/, monitoring/, deployment-docs/
├── AMY-A&D/         research/, architecture/{HLD,LLD,architecture-decisions,diagrams}, api-design/, database-design/, ...
├── .github/workflows/
├── CLAUDE.md
└── README.md
```

## 3. Files moved and reorganized ✅

* The move used `git mv`. Git detects 263 renames, so file history is preserved.
* Totals: 545 files changed, 149 added, 129 deleted. The deletions are mostly
  the 114 empty frontend placeholders and superseded duplicates.
* The full old path → new path table is in `MIGRATION_MAPPING.md`.

## 4. Architecture implemented ✅

The backend is layered:

* API (`api/v1`) → orchestrator → agents
* Agents → AI manager → providers
* Repositories hold state; integrations talk to external services

All configuration lives in `core/config.py`, driven by env.

The frontend is feature-based and calls the backend only through a central API
client. The WebSocket is a service.

Design documents: HLD, LLD and ADR-001..007 (section 12).

## 5. Backend implementation status

| Item | Status |
|---|---|
| Layered packages, `/api/v1` with hidden legacy `/api` alias, lifespan startup | ✅ |
| Write requests require `X-AMY-Client`; WebSocket origin allow-list | ✅ |
| Bug fixes: router intent priority, NL schedule command, scheduler status restore, real task cancellation | ✅ (tests) |
| Health endpoint shows whether AI is configured, without naming the vendor | ✅ |
| Placeholder modules (`tools/`, `security/`, `voice/`, some services) | 🔶 kept as stubs, documented |
| Authentication / users | ⏳ not present (as in the original) |

## 6. Frontend implementation status

| Item | Status |
|---|---|
| `App.tsx` monolith split into app, features, components, services, store and hooks | ✅ |
| Central `apiRequest` client: env base URL, timeout, `X-AMY-Client`, error normalization | ✅ |
| WebSocket reconnect + task polling | ✅ (Playwright E2E) |
| UI look preserved (same CSS classes) | ✅ (screenshots) |
| Unused deps `axios`, `framer-motion`, `lucide-react` | 🔶 kept pending your decision |

## 7. AI provider integration status

| Provider | Status |
|---|---|
| Interface, factory, manager (timeout, one retry, vendor-neutral errors) | ✅ unit tests |
| Mock (default with `MOCK_MODE=true`) | ✅ |
| Claude (default when not mocked; `claude-opus-5-5`, streaming, structured JSON output, web search, refusal fallback on by default via `CLAUDE_REFUSAL_FALLBACK`) | 🟡 request shape unit-tested; **no live call made** (no key) |
| OpenAI (original logic behind the interface) | 🟡 not verified live |
| Gemini (`google-genai`, optional requirements) | 🟡 not verified |
| AWS Bedrock | ⏳ **not implemented**. Selecting it raises a clear "not available yet" error. The interface is ready for it |

The provider is never exposed to users. Keys exist only in backend env.

## 8. API integration status ✅

The frontend reaches the backend through `/api/v1`: the Vite proxy in
development and nginx in Docker. Verified paths:

* command → agents → draft → approve → publish (mock)
* WebSocket events
* the 403 response without the client header

## 9. Database status 🔶

* The runtime still uses the in-memory store behind `repositories.get_store()`.
  Data is lost on restart, as in the original.
* The SQLAlchemy schema (24 tables) and seeding were verified on Postgres.
  `init_db` now enables `pgvector`, which the compose image provides.
* Wiring the repositories to Postgres is ⏳ planned.
* `reset_database.py` is now guarded.

## 10. Docker status ✅

* Non-root images: backend uid 10001, nginx uid 101.
* Health checks on all services.
* No keys baked into images.
* Only `:8080` is published.
* `docker compose up --build` gave a healthy stack and E2E passed through nginx, WebSocket included.

Note: the in-sandbox build needed a proxy CA injected into a scratch copy. The
committed Dockerfiles were not changed for this.

## 11. Jenkins status 🟡

* Multibranch Jenkinsfile, stage scripts and the prod manual approval gate
  (`amy-release-managers`) are written.
* Scripts pass `bash -n`, and the commands they run were run locally.
* It has **not run on a real Jenkins**; none was available.
* Setup steps: `AMY-Deployment/deployment-docs/JENKINS_SETUP.md`.
* GitHub Actions CI is 🟡: the YAML is written and runs once the branch is pushed.

## 12. HLD and LLD documentation ✅

* `architecture/HLD/HLD.md`, `architecture/LLD/LLD.md`, ADR-001..007
* API, database, system, security, testing and deployment designs
* All 16 Mermaid diagrams validated as rendering

## 13. CLAUDE.md files created ✅

* Root `CLAUDE.md`
* `AMY-backend/CLAUDE.md`
* `AMY-frontend/CLAUDE.md`
* `AMY-Deployment/CLAUDE.md`
* `AMY-A&D/CLAUDE.md`

Each folder also has a README.

## 14. Hardcoded data removed or migrated ✅

* Company profile moved from Python to `config/company_profile.json`.
* URLs, ports, timeouts and model names now come from env.
* `.env.example` files contain placeholders only.
* The secret-pattern scan of the commit is clean.
* Mock data remains only in the explicit mock provider and mock mode.

## 15. Tests executed and results

| Check | Result |
|---|---|
| Backend pytest (unit + integration, offline) | ✅ 37 passed |
| Ruff on new and changed layers | ✅ clean |
| Frontend `tsc`, Vitest, production build | ✅ typecheck, 11 passed, build OK |
| Playwright E2E (dev servers and Docker/nginx) | ✅ 0 console errors |
| `docker compose config` for dev/stage/prod | ✅ |
| Live AI calls, Jenkins run, LinkedIn publish | not run (no keys or infrastructure) |

Details: `../testing/TEST_STRATEGY_AND_RESULTS.md`.

## 16. Application startup instructions

See the root `README.md`. In short:

* **Docker:**
  ```bash
  docker compose -f AMY-Deployment/docker/docker-compose.yml up --build
  ```
  Then open http://localhost:8080.
* **Local (PowerShell):** create a venv and install `requirements\dev.txt` in
  `AMY-backend`, then start uvicorn on :8000. Run `npm ci` and `npm run dev` in
  `AMY-frontend`, then open http://127.0.0.1:5173.
* **Real AI:** in `AMY-backend/.env` set:
  ```
  MOCK_MODE=false
  AI_PROVIDER=claude
  ANTHROPIC_API_KEY=<your key>
  ```
  Create the key in the Claude Console. Never commit it.

## 17. Git branch status

| Item | Status |
|---|---|
| Local `dev` with commit `4b6b83d`; original `f44565d` untouched; no force-push or history rewrite | ✅ |
| Push `dev`; create `stage` and `prod` | ⛔ GitHub is not linked to the session that did the work |
| `prod` as default branch | ⛔ needs the push plus admin rights on the repository |
| Delete `main` | ⏳ only after verification **and** your explicit approval |

## 18. Remaining issues

* Persistence is in memory only.
* No user authentication.
* Placeholder backend modules remain.
* The legacy `/api` alias is still present.
* Pre-existing lint findings remain in untouched modules.
* Natural-language publish needs a post id.
* Competitor and keyword results are not stored.

## 19. Pending approvals

1. GitHub access (link GitHub to Claude, or push from your machine).
2. Creating `stage` and `prod`, and setting `prod` as default. The repository owner must do the default-branch change.
3. Deleting `main`.
4. Removing the unused frontend dependencies.
5. Any production deployment.

## 20. Recommended next development steps

1. Push, create the branches and protect them (`AMY-Deployment/deployment-docs/BRANCHING_STRATEGY.md`).
2. Add `ANTHROPIC_API_KEY` and run one live Claude smoke test.
3. Move repositories to Postgres with Alembic migrations.
4. Add authentication (single operator first).
5. Stand up Jenkins with the documented credentials and do a dry run to DEV.
6. Implement the Bedrock provider behind the existing interface.
7. Add metrics and alerting (`AMY-Deployment/monitoring/README.md`).

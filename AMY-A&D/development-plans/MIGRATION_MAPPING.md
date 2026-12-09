# Migration Mapping — old path → new path

Source: commit `f44565d` (branch `main`). Target: branch `dev`.
All moves were done with `git mv`, so `git log --follow <new path>` shows the
original history of every file that kept its content. (Git's rename detection
may pair *identical one-line placeholder files* arbitrarily; that does not
affect real source files.)

## 1. Top level

| Old | New | Notes |
|---|---|---|
| `backend/` | `AMY-backend/` | whole tree moved, then layered (below) |
| `frontend/` | `AMY-frontend/` | whole tree moved, then `src/` restructured (below) |
| `docker/backend/Dockerfile`, `docker/frontend/Dockerfile` | `AMY-Deployment/docker/{backend,frontend}/Dockerfile` | placeholders replaced with real multi-stage images |
| `docker-compose.yml` | `AMY-Deployment/docker/docker-compose.yml` | now runs postgres + backend + frontend |
| `docker/postgres/README.md` | `AMY-A&D/legacy/docker-postgres-README.md` | placeholder kept for history |
| `docs/**` (placeholders) | `AMY-A&D/legacy/placeholder-docs/**` | unchanged |
| `prompts/**` (placeholders) | `AMY-A&D/research/ai-research/prompt-library/**` | unchanged; real prompts live in `AMY-backend/app/agents/*/prompts.py` |
| `database/**` (placeholders) | `AMY-A&D/legacy/database-folder/**` | unchanged |
| `PROJECT_STRUCTURE.md` | `AMY-A&D/legacy/PROJECT_STRUCTURE.md` | outdated tree, kept for history |
| `scripts/database/*` | `AMY-backend/scripts/database/*` | `reset_database.py` fixed + guarded |
| `scripts/setup|start|stop/*` | `AMY-Deployment/scripts/windows/*` | placeholders replaced with working scripts |
| `scripts/utilities/README.md` | `AMY-A&D/legacy/scripts-utilities-README.md` | placeholder |
| `tests/README.md`, `tests/e2e`, `tests/fixtures` | `AMY-backend/tests/README-root-tests.md`, `AMY-backend/tests/{e2e,fixtures}` | |
| `.env.example` | `AMY-backend/.env.example` | rewritten (AI provider settings, placeholders only) |
| — | `AMY-frontend/.env.example`, `AMY-Deployment/environments/{dev,stage,prod}/.env.example` | new |
| `.github/workflows/*.yml` | same path | GitHub requires root location; now real CI for new paths |
| `README.md`, `LICENSE`, `.gitignore` | same path | README rewritten; `.gitignore` extended |
| audit docs (untracked, phase A) | `AMY-A&D/research/initial-audit/*` | |

## 2. Backend (`backend/app` → `AMY-backend/app`)

| Old | New |
|---|---|
| `app/config.py` | `app/core/config.py` |
| `app/middleware/error_handler.py` | `app/core/exceptions.py` (handlers still re-exported by `app/middleware`) |
| `app/utils/logging.py` | `app/core/logging.py` |
| — | `app/core/security.py` (new: client-header middleware, WS origin check) |
| `app/api/routes/*.py` | `app/api/v1/endpoints/*.py` |
| — | `app/api/v1/router.py` (new aggregator; mounted at `/api/v1` and legacy `/api`) |
| `app/dependencies.py` | `app/api/dependencies.py` |
| `app/api/test_health.py` | `tests/api/test_health.py` |
| `app/providers/openai/client.py`, `image.py` | `app/ai/providers/openai/client.py`, `image.py` (adapted to the AI interfaces) |
| `app/providers/openai/models.py`, `exceptions.py` | removed → `app/ai/interfaces.py`, `app/ai/exceptions.py` |
| `app/providers/factory.py` | `app/integrations/search/factory.py` (OpenAI factory removed; AI via `app/ai`) |
| `app/providers/search/openai_search.py` | `app/integrations/search/ai_search.py` (provider-neutral) |
| `app/providers/search/*` | `app/integrations/search/*` |
| `app/providers/linkedin/*` | `app/integrations/linkedin/*` |
| `app/providers/voice/*`, `app/providers/wakeword/*` | `app/integrations/voice/*`, `app/integrations/wakeword/*` (still placeholders) |
| `app/services/in_memory_store.py` | `app/repositories/in_memory_store.py` |
| hardcoded brand profile in the store | `config/company_profile.json` + `app/repositories/company_profile.py` |
| `app/init_db.py` | `app/database/init_db.py` (matches `seed.py` import) |
| `app/models/agent.py` (copy of LinkedInAgent) | `app/models/agent.py` (real `Agent` SQLAlchemy model) |
| — | `app/ai/{interfaces,exceptions,factory,manager}.py`, `app/ai/providers/{claude,gemini,bedrock,mock}.py` |
| `requirements.txt`, `requirements-dev.txt` | `requirements/{base,dev,gemini}.txt` (root files now `-r` includes) |
| all other `app/**` | same relative path |

Import paths were rewritten mechanically (`app.config` → `app.core.config`,
`app.providers.*` → `app.integrations.*` / `app.ai.*`,
`app.services.in_memory_store` → `app.repositories.in_memory_store`, …).

## 3. Frontend (`frontend/src` → `AMY-frontend/src`)

| Old | New |
|---|---|
| `App.tsx` (891 lines) | `features/command-center/CommandCenterPage.tsx` + `features/command-center/components/*` (same markup and CSS classes) |
| state + logic inside `App.tsx` | `store/commandCenterStore.ts` (reducer), `contexts/CommandCenterContext.tsx` |
| inline `fetch("/api/amy/command")` | `services/api/client.ts` + `services/api/{amy,tasks,health}.ts` |
| — | `services/integrations/eventSocket.ts` (WS with reconnect), `hooks/useTaskTracker.ts`, `hooks/useSpeechRecognition.ts` |
| inline agent lists / keyword maps | `constants/agents.ts` |
| inline types | `types/{api,tasks,agents,chat}.ts` |
| — | `app/{App.tsx,routes,providers,layouts}`, `config/env.ts`, `components/{common,ui}` |
| `styles.css` | `styles/global.css` (unchanged content) |
| `hooks/*.{js,ts}`, `services/**/*.{js,ts}`, `stores/*`, `types/*` placeholders (114 files incl. `.gitkeep`) | removed — replaced by the real modules above |
| `pages/*/.gitkeep`, `components/*/.gitkeep` | removed — features live in `features/<name>/` |
| `tsconfig.tsbuildinfo` (tracked build artefact) | untracked + ignored |
| — | `tests/*.test.ts(x)` (Vitest) |

## 4. API paths

| Old | New |
|---|---|
| `/api/<resource>` | `/api/v1/<resource>` (canonical, in OpenAPI) |
| `/api/<resource>` | still served as a hidden legacy alias (remove when no client uses it) |
| `/ws` | `/ws` (now origin-checked) |

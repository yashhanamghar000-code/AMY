# Database Documentation

*Verified against commit `f44565d`.*

## TL;DR — two data layers, only one works

| Layer | Where | Used at runtime? | Status |
|---|---|---|---|
| **InMemoryStore** | `backend/app/services/in_memory_store.py` | **Yes — the only data layer** | Works; all data lost on restart |
| PostgreSQL 17 + pgvector via SQLAlchemy 2 async / Alembic | `app/database/*`, `app/models/*`, `alembic/`, `docker-compose.yml` | No | **Broken — cannot import or create schema** |

`GET /` and `/api/health` both report `"storage": "in_memory"` and `"database": "disabled_for_now"`.

## 1. Runtime data model (InMemoryStore)

Singleton `store = InMemoryStore()` (`in_memory_store.py:479`). All records are plain dicts.

| Collection | Type | Record shape (as written by code) | Writers | Readers |
|---|---|---|---|---|
| `tasks` | dict by id | `{id, command, task_type, status, progress, priority, result, error}` | TaskManager / executor / routes | `/api/tasks*` |
| `agents` | dict by name | registry copy | startup | `/api/agents` |
| `research` | list | `{id (time_ns str), task_id, topic, result, created_at, duration_ms}` | ResearchAgent | `/api/research*`, ContentAgent (latest) |
| `posts` | list | `{id, task_id, status, content_type, title, hook, body, cta, keywords, hashtags, visual_concept, sources_used, created_at, duration_ms, [linkedin_post_id], [rejection_reason]}` | ContentAgent, approval, LinkedInAgent, scheduler | content/creative/linkedin/calendar routes |
| `memory` | list | `{id, content, memory_type, metadata}` | ContentAgent (`past_post`) | `/api/memory*`, ContentAgent |
| `assets` | list | `{id, post_id, asset_type, file_path, mime_type, provider, created_at}` | CreativeAgent | `/api/creative` |
| `scheduled_posts` | list | `{id, post_id, scheduled_at, status, created_at, [result], [error]}` | SchedulerService | `/api/calendar` |
| `publish_attempts` | list | `{task_id, post_id, status, [linkedin_post_id], [provider], [error], created_at}` | LinkedInAgent | **no reader / endpoint** |
| `competitors`, `keywords`, `analytics` | list | — | **never written** | analytics route returns empty list |
| `linkedin_account` | dict/None | — | **never written** | `/api/linkedin/status` (real mode) |
| `company_profile` | dict | hardcoded CTons brand profile | (update method unused) | ContentAgent, `/api/memory/company` |

Characteristics: no validation at store level, no uniqueness checks, lookups are linear scans,
records are mutated in place (returned dicts are live references), no deletion endpoints
(memory `delete` exists in service only), no concurrency control (single asyncio loop makes this
mostly safe, but check-then-act sequences span `await`s — e.g. publish duplicate check in
`LinkedInAgent.run` happens before the awaited provider call, so two concurrent publish requests
for the same post could both publish).

## 2. Planned relational schema (SQLAlchemy models)

All models inherit `TimestampMixin` (`created_at`, `updated_at`, tz-aware, Python-side defaults)
and use `UUID(as_uuid=True)` PKs with `uuid4` defaults. JSON columns use PostgreSQL `JSONB`.
No `relationship()` declarations exist — only FK columns.

```mermaid
erDiagram
  users ||--o{ audit_logs : "user_id SET NULL"
  users ||--o{ conversation_sessions : "user_id CASCADE"
  users ||--o{ tasks : "created_by SET NULL"
  conversation_sessions ||--o{ conversation_messages : "session_id CASCADE"
  companies ||--o{ tasks : "company_id SET NULL"
  companies ||--o{ posts : "company_id CASCADE"
  companies ||--o{ competitors : "company_id CASCADE (NOT NULL)"
  companies ||--o{ content_pillars : "company_id CASCADE (NOT NULL)"
  companies ||--o{ keywords : "company_id CASCADE"
  companies ||--o{ hashtags : "company_id CASCADE"
  companies ||--o{ memories : "company_id CASCADE"
  companies ||--o{ research_reports : "company_id CASCADE"
  research_reports ||--o{ research_sources : "research_report_id CASCADE"
  posts ||--o{ post_variants : "post_id CASCADE"
  posts ||--o{ assets : "post_id SET NULL"
  posts ||--o| scheduled_posts : "post_id CASCADE UNIQUE"
  tasks ||--o{ task_steps : "task_id CASCADE"
  tasks ||--o{ agent_runs : "task_id CASCADE"
  tasks ||--o{ agent_logs : "task_id CASCADE"
  tasks ||--o{ tool_calls : "task_id CASCADE"
  agent_runs ||--o{ tool_calls : "agent_run_id SET NULL"
  AGENTS_MISSING ||--o{ agent_runs : "agent_id CASCADE"
  AGENTS_MISSING ||--o{ agent_logs : "agent_id SET NULL"

  users {
    uuid id PK
    string name
    string email UK
    bool is_active
  }
  companies {
    uuid id PK
    string name
    text description
    string website
    string industry
    text target_audience
    text brand_voice
    text preferred_cta
    text visual_style
    bool autonomous_publishing
  }
  posts {
    uuid id PK
    uuid company_id FK
    string status
    string content_type
    string title
    text hook
    text body
    text cta
    jsonb keywords
    jsonb hashtags
    text visual_concept
    string linkedin_post_id UK
  }
  tasks {
    uuid id PK
    string task_type
    string status
    text command
    jsonb result
    text error
    int progress
    int retry_count
    string priority
    uuid company_id FK
    uuid created_by FK
  }
  scheduled_posts {
    uuid id PK
    uuid post_id FK
    datetime scheduled_at
    string status
    string scheduler_job_id
  }
  memories {
    uuid id PK
    uuid company_id FK
    string memory_type
    text content
    jsonb metadata_json
    vector embedding "1536, if pgvector installed"
  }
  linkedin_accounts {
    uuid id PK
    uuid company_id "no FK"
    string provider_account_id
    string display_name
    string access_token_encrypted
    string refresh_token_encrypted
    bool is_connected
    jsonb metadata_json
  }
  integrations {
    uuid id PK
    string provider
    string status
    jsonb configuration
    text error_message
  }
```
(`AGENTS_MISSING` = the `agents` table referenced by FKs but not defined anywhere.)

### Table list (23 tables defined)

`users, companies, posts, post_variants, assets, scheduled_posts, tasks, task_steps, agent_runs,
agent_logs, tool_calls, research_reports, research_sources, memories, competitors,
content_pillars, keywords, hashtags, linkedin_accounts, integrations, audit_logs,
conversation_sessions, conversation_messages`.

### Indexes and constraints

- Unique: `users.email`, `posts.linkedin_post_id`, `scheduled_posts.post_id` (one schedule per post
  ever — would block re-scheduling after a failure).
- Indexed: `companies.name`, `posts.status`, `tasks.task_type`, `tasks.status`, `memories.memory_type`,
  `keywords.keyword`, `hashtags.hashtag`, `research_reports.topic`, `scheduled_posts.scheduled_at`,
  `integrations.provider`, `linkedin_accounts.provider_account_id`, FK columns on
  `agent_runs`, `task_steps`, `tool_calls`, `research_sources`, `post_variants`, `conversation_messages`.
- Missing: FK indexes on `posts.company_id`, `memories.company_id`, `assets.post_id`,
  `agent_logs.task_id`; no vector index on `memories.embedding`; no FK on
  `linkedin_accounts.company_id`.
- `Memory.embedding` is only defined if `pgvector` imports — schema varies by environment.

## 3. Verified defects in the DB layer

| # | Defect | Evidence (verified 2026-12-09) |
|---|---|---|
| DB-1 | `app/models/agent.py` contains a duplicate `LinkedInAgent` class, not an `Agent` model. `from app.models.agent import Agent` (`models/__init__.py:1`) → `ImportError`. Breaks `import app.models`, `alembic`, `init_db`. | `python -c "import app.models"` → ImportError |
| DB-2 | No `agents` table → `agent_runs.agent_id`, `agent_logs.agent_id` FKs unresolvable. | DDL compile → `NoReferencedTableError` |
| DB-3 | `requirements.txt` `sqlalchemy>=2.0,<3` resolves to 2.1.x, which does not install `greenlet`; async engine import fails. | `import app.init_db` → "requires that the Python 'greenlet' library is installed" |
| DB-4 | `backend/seed.py` imports `app.database.init_db.initialize_database`; module is `app/init_db.py`. | `ModuleNotFoundError: No module named 'app.database.init_db'` |
| DB-5 | `scripts/database/reset_database.py` imports `backend.app...` but internal imports use `app...`; also **drop_all** (destructive). | `ModuleNotFoundError: No module named 'app'` (import check only; not executed) |
| DB-6 | `alembic/versions/` is empty — no migrations; `database/migrations/` and `app/database/migrations/` are duplicate empty dirs. | file listing |
| DB-7 | `alembic/env.py` uses a sync `engine_from_config` with a `postgresql+psycopg` URL (sync psycopg3 works) — OK in principle, but blocked by DB-1. | code read |
| DB-8 | Status columns are free strings (no enums/check constraints); timestamps use Python-side `default` (no `server_default`). | models |

## 4. Record lifecycles (runtime)

**Post:** created by ContentAgent (`DRAFT`) → `/review` (`REVIEW`) → `/approve` (`APPROVED`) →
`/linkedin/publish` (`PUBLISHED` + `linkedin_post_id`, publish attempt appended) **or**
`/calendar/schedule` (`SCHEDULED` → fires → `FAILED` due to TD-02). `reject()` → `DRAFT` (no
route). Never deleted. Assets reference posts by id; memory notes reference post id in metadata.

**Task:** created `CREATED` → executor `RUNNING` → `COMPLETED`/`FAILED`; `/cancel` → `CANCEL_REQUESTED`
(overwrites any state). Never deleted.

**Research:** append-only; ContentAgent uses the most recent report regardless of topic.

## 5. Data-isolation note

There is a single tenant and no user identity, so "leakage between users" does not apply in
the current design. Any client that can reach the port (or any web origin via WebSocket — see
SECURITY_AUDIT.md S-1) can read all data.

## 6. Safe local DB usage (once fixed)

`docker compose up -d postgres` starts `pgvector/pgvector:pg17` on `5432` with dev credentials
from `docker-compose.yml`. The audit did **not** start it, because no schema can be created until
DB-1…DB-3 are fixed and the running app does not use it.

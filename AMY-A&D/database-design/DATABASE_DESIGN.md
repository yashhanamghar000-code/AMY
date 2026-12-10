# Database Design (v0.3.0)

**Runtime:** PostgreSQL (stage/prod, Docker) or SQLite (local dev, tests),
SQLAlchemy 2 async, migrations with Alembic (`AMY-backend/alembic/`, revision `0001`).
Decision: [ADR-008](../architecture/architecture-decisions/ADR-008-multi-tenant-workspaces.md).

```mermaid
erDiagram
  users ||--o{ memberships : has
  workspaces ||--o{ memberships : has
  workspaces ||--o{ invitations : has
  workspaces ||--|| company_profiles : has
  workspaces ||--o| linkedin_connections : has
  workspaces ||--o{ records : owns
  workspaces ||--o{ usage_counters : meters
  workspaces ||--o{ audit_logs : logs
```

| Table | Purpose / key columns |
|---|---|
| `users` | email (unique, lower-case), password_hash (scrypt) or google_sub, session_version |
| `workspaces` | name, slug, plan, plan_status, stripe ids, onboarding_completed |
| `memberships` | workspace_id + user_id (unique), role |
| `invitations` | email, role, token_hash (unique), expires_at, accepted_at |
| `company_profiles` | workspace_id (PK), data JSON (brand profile) |
| `records` | workspace_id, kind (task, post, research, competitor, keyword, memory, asset, scheduled_post, publish_attempt, analytics), status, due_at, data JSON |
| `linkedin_connections` | workspace_id (PK), author URN, display name, encrypted access/refresh tokens, expiry |
| `usage_counters` | workspace_id + metric + period (PK), value |
| `audit_logs` | workspace_id, user_id, action, target, details, ip, created_at |

Indexes: `records (workspace_id, kind, created_at)` for lists and
`records (kind, status, due_at)` for the scheduler.

## Verified (2026-12-10)
* `alembic upgrade head` on PostgreSQL 16 and SQLite; `alembic check` reports no drift.
* Full backend test suite passes on SQLite (default) and PostgreSQL 16
  (`AMY_TEST_DATABASE_URL`).

## Rules
* Every query for tenant data goes through `WorkspaceStore` or filters by `workspace_id`.
* Destructive scripts (`scripts/database/reset_database.py`) need
  `--confirm-destroy-all-data` and refuse stage/prod.
* Schema changes: new Alembic revision (`alembic revision --autogenerate`), never edit `0001`.
* The previous single-company pgvector schema is archived in `../legacy/pgvector-schema/` (unused).

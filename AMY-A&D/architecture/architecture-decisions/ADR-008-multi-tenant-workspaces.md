# ADR-008 — Multi-tenant workspaces in one database

**Status:** Accepted (2026-12-10). Supersedes [ADR-005](ADR-005-keep-in-memory-store.md).

## Context
AMY was built for one company (CTons): an in-memory store, one hardcoded
company profile and one global LinkedIn token. To serve many companies, data
must persist, scale across processes and be strictly separated per company.

## Decision
* A **workspace** is one company. Users join workspaces through **memberships**
  with a role. A user can belong to several workspaces (agencies).
* One shared database (PostgreSQL in stage/prod, SQLite for local dev/tests),
  every tenant row carries `workspace_id` (shared schema, row-level tenancy).
* Relational tables for accounts and billing (`users`, `workspaces`,
  `memberships`, `invitations`, `company_profiles`, `linkedin_connections`,
  `usage_counters`, `audit_logs`). Agent outputs (tasks, posts, research,
  keywords, assets, schedules…) go to one JSON document table `records`
  (`kind`, `status`, `due_at`, `data`), indexed by `(workspace_id, kind, created_at)`.
* `WorkspaceStore(workspace_id)` is the only data access path for agent data;
  the workspace comes from a context variable set by the auth dependency
  (requests) or the job payload (worker). Code cannot query without a workspace.
* Schema changes go through Alembic (`alembic upgrade head`).

## Consequences
+ Data survives restarts; any number of API/worker processes share it.
+ Isolation is enforced in one place and covered by tests (cross-workspace
  reads/writes return 404/403).
+ The agent code kept its dict-based records, so agents changed little.
− JSON documents are less strictly typed than columns; fields used for
  filtering (`status`, `due_at`) are real columns.
− Row-level tenancy relies on code discipline (no DB row-level security yet).

## Alternatives considered
* Database or schema per tenant — strong isolation but costly operations and migrations.
* Fully relational tables for every agent output — more migrations for little gain now.

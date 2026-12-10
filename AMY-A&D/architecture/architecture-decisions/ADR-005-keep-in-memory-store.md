# ADR-005 — Keep the in-memory store behind a repository seam

**Status:** Superseded by [ADR-008](ADR-008-multi-tenant-workspaces.md) (2026-12-10)

## Context
All runtime data lives in `InMemoryStore`. The SQLAlchemy layer was broken.
Rewriting persistence during a structural migration risks breaking the app.

## Decision
Move the store to `app/repositories/`, expose `get_store()`, externalize the
company profile to JSON, and repair the SQLAlchemy layer (Agent model,
greenlet, seed) without switching the runtime to PostgreSQL yet.

## Consequences
+ Zero behaviour change; DB schema verified creatable; clear seam for a `PostgresStore`.
− Data is still lost on restart; scheduled jobs are in-process only.

# ADR-003 — `/api/v1` with a hidden legacy `/api` alias

**Status:** Accepted (2026-12-09)

## Context
All routes lived under `/api`. Versioning was requested without breaking
existing scripts/bookmarks.

## Decision
Mount the aggregated router at `/api/v1` (documented in OpenAPI) and again at
`/api` with `include_in_schema=False`. The frontend uses `/api/v1` via
`VITE_API_BASE_URL`.

## Consequences
+ No breaking change; clean path to `/api/v2`.
− Two URL spaces until the alias is removed (tracked in MIGRATION_PROGRESS).

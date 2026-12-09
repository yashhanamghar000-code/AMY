# Architecture Decision Records

| ADR | Title | Status |
|---|---|---|
| [001](ADR-001-monorepo-four-top-level-folders.md) | Single repository with four top-level folders | Accepted |
| [002](ADR-002-provider-independent-ai-layer.md) | Provider-independent AI layer, Claude as default | Accepted |
| [003](ADR-003-api-versioning.md) | `/api/v1` with a hidden legacy `/api` alias | Accepted |
| [004](ADR-004-csrf-header-and-ws-origin.md) | Custom request header + WebSocket origin check instead of auth (interim) | Accepted (interim) |
| [005](ADR-005-keep-in-memory-store.md) | Keep the in-memory store behind a repository seam for now | Accepted |
| [006](ADR-006-frontend-feature-structure.md) | Feature-based frontend with reducer + context, no new state library | Accepted |
| [007](ADR-007-branching-and-cicd.md) | `feature → dev → stage → prod`, Jenkins with manual prod gate | Accepted |

Template: Context · Decision · Consequences · Alternatives considered.

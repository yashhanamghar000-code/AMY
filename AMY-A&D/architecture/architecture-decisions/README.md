# Architecture Decision Records

| ADR | Title | Status |
|---|---|---|
| [001](ADR-001-monorepo-four-top-level-folders.md) | Single repository with four top-level folders | Accepted |
| [002](ADR-002-provider-independent-ai-layer.md) | Provider-independent AI layer, Claude as default | Accepted |
| [003](ADR-003-api-versioning.md) | `/api/v1` with a hidden legacy `/api` alias | Accepted |
| [004](ADR-004-csrf-header-and-ws-origin.md) | Custom request header + WebSocket origin check instead of auth (interim) | Kept as CSRF defence; access control by ADR-009 |
| [005](ADR-005-keep-in-memory-store.md) | Keep the in-memory store behind a repository seam for now | Superseded by ADR-008 |
| [006](ADR-006-frontend-feature-structure.md) | Feature-based frontend with reducer + context, no new state library | Accepted |
| [007](ADR-007-branching-and-cicd.md) | `feature → dev → stage → prod`, Jenkins with manual prod gate | Accepted |
| [008](ADR-008-multi-tenant-workspaces.md) | Multi-tenant workspaces in one database | Accepted |
| [009](ADR-009-accounts-sessions-roles.md) | Accounts, sessions and roles | Accepted |
| [010](ADR-010-job-queue-and-worker.md) | Redis job queue and worker processes | Accepted |
| [011](ADR-011-plans-usage-billing.md) | Plans, usage limits and Stripe billing | Accepted |
| [012](ADR-012-local-ai-models.md) | Local AI models (Ollama + ComfyUI) as the default | Accepted |

Template: Context · Decision · Consequences · Alternatives considered.

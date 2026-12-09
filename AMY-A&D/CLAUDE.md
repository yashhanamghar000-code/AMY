# CLAUDE.md — AMY-A&D (Analysis & Design)

All research, architecture and planning documents. No runtime code.

## Map

| Path | Contents |
|---|---|
| `research/INITIAL_REPOSITORY_AUDIT.md` | Pre-migration audit summary + status of each finding |
| `research/initial-audit/` | Detailed audit snapshot (old paths; historical, don't edit) |
| `research/{product-research,competitor-analysis,technical-research,ai-research,future-roadmap}/` | Research areas |
| `research/ai-research/prompt-library/` | Original placeholder prompts (real prompts are in backend agents) |
| `architecture/HLD/HLD.md`, `architecture/LLD/LLD.md` | High- and low-level design (mandatory reading before structural changes) |
| `architecture/architecture-decisions/` | ADRs (numbered, immutable once accepted; supersede with a new ADR) |
| `architecture/diagrams/` | Index of Mermaid diagrams |
| `api-design/`, `database-design/`, `system-design/`, `security/`, `testing/`, `deployment/` | Topic designs and status |
| `development-plans/MIGRATION_MAPPING.md` | old path → new path |
| `development-plans/MIGRATION_PROGRESS.md` | Stage tracker — update it with every significant change |
| `legacy/` | Original placeholder docs/files kept for history |

## Rules
* Mark status honestly: verified / implemented-not-verified / partial / blocked / planned.
  Never describe Bedrock (or anything else) as implemented before it is.
* No secrets, tokens, internal hostnames or personal data in documents.
* Mermaid diagrams must render (keep node ids simple; quote labels with special characters).
* When code changes architecture: update LLD (and HLD if user-visible), add an ADR for decisions.

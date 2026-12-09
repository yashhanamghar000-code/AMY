# ADR-001 — Single repository with four top-level folders

**Status:** Accepted (2026-12-09)

## Context
The original repo mixed backend, frontend, placeholder docs, prompts and
scripts at the root. The owner wants one folder `AMI` with `AMY-backend`,
`AMY-frontend`, `AMY-Deployment` and `AMY-A&D`, one Git repository, history preserved.

## Decision
Keep one Git repository at the root. Move code with `git mv` into the four
folders. `.github/` stays at the root (GitHub requirement). Docker build
context is the repository root so images can combine app code and deployment
config (nginx).

## Consequences
+ One clone, atomic changes across layers, history kept (`git log --follow`).
+ Clear ownership per folder; each has its own `CLAUDE.md`/README.
− `&` in `AMY-A&D` must be quoted in shells; documentation lives outside the
  Docker build context by design (`.dockerignore`).

## Alternatives
Separate repositories per folder (rejected: owner asked for one repo, more
coordination overhead); Git submodules (rejected: "no nested repositories").

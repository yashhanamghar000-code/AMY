# ADR-007 — Branching and CI/CD

**Status:** Accepted (2026-12-09)

## Decision
* Branches: `feature/*` → PR into `dev` → promote to `stage` → promote to `prod`.
  `prod` becomes the default branch. `main` is deleted only after explicit
  owner approval once the new branches are verified.
* Jenkins multibranch pipeline (`AMY-Deployment/jenkins/Jenkinsfile`): tests,
  security checks, image build on every branch; push + deploy for
  `dev`/`stage` automatically; `prod` requires an `input` approval by
  `amy-release-managers`. All credentials are Jenkins credential IDs.
* GitHub Actions run backend/frontend tests on PRs and on the three branches.

## Consequences
+ Production changes are always reviewed and approved.
− Requires Jenkins credentials and hosts to be configured (not in Git).

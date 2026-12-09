# Branching strategy

```
feature/<topic> ──PR──▶ dev ──PR──▶ stage ──PR──▶ prod (default branch)
```

| Branch | Purpose | Protection (recommended GitHub rules) |
|---|---|---|
| `prod` | What runs in production; default branch | PR only, 1+ review, CI green, no force-push, no deletion |
| `stage` | Release candidate, QA | PR only, CI green, no force-push |
| `dev` | Integration of finished features | PR only, CI green |
| `feature/*` | One change each | none |
| `hotfix/*` | Urgent fix from `prod` | merge to `prod`, then back to `stage` and `dev` |

## Rules

* No direct commits to `stage` or `prod`. Promote by pull request
  (`dev → stage`, `stage → prod`).
* No force-push to shared branches. Don't rewrite published history.
* Production deploys only from `prod`, through Jenkins, after manual approval.

## Migration from `main`

The original repository used `main`. The migration plan:

1. Push `dev` with the restructuring.
2. Create `stage` and `prod`. Make `prod` the default branch (repository admin).
3. Keep `main` until the new branches are verified. Deleting `main` needs the
   owner's **explicit approval**; never do it automatically.

Current status: see `../../AMY-A&D/development-plans/MIGRATION_PROGRESS.md`.

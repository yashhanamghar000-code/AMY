# Deployment Architecture

Implementation: [`../../AMY-Deployment/`](../../AMY-Deployment/README.md).

```mermaid
flowchart LR
  dev[Developer] -->|push feature/*| gh[(GitHub)]
  gh -->|PR merge| devb[dev branch]
  devb -->|promote PR| stageb[stage branch]
  stageb -->|promote PR| prodb[prod branch]
  gh --> J[Jenkins multibranch]
  J -->|test + build + push| REG[(Container registry)]
  J -->|auto| DEV[DEV host]
  J -->|auto| STG[STAGE host]
  J -->|manual approval| PRD[PROD host]
  REG --> DEV & STG & PRD
```

Each host runs `docker compose` with `docker/docker-compose.yml` +
`environments/<env>/docker-compose.override.yml` and a `.env` delivered from a
Jenkins secret file (mode 600). Services: postgres, redis, backend (API; applies Alembic migrations on start),
worker (agents + scheduler; scale with `--scale worker=N`), frontend. Only the frontend (nginx :8080) is published;
TLS termination is expected in front (load balancer or host nginx).

| Env | Branch | Deploy | MOCK_MODE | Notes |
|---|---|---|---|---|
| dev | `dev` | automatic | true (default) | may run with test keys |
| stage | `stage` | automatic | false | production-like; needs `SECRET_KEY`, LinkedIn app, optional Stripe test keys |
| prod | `prod` | manual approval (`amy-release-managers`) | false | default branch |

Rollback: redeploy the previous image tag (`deploy.sh <env> <host> <old-tag> <env-file>`).

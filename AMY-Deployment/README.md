# AMY-Deployment

Everything needed to build, run and deliver AMY.

## Local stack

From the repository root:

```bash
docker compose -f AMY-Deployment/docker/docker-compose.yml up --build
```

Then open http://localhost:8080. Services:

| Service | Image | Exposed | Health |
|---|---|---|---|
| frontend | nginx-unprivileged + SPA | `:8080` (`AMY_HTTP_PORT`) | `/healthz` |
| backend | python 3.12 slim (API, runs `alembic upgrade head` on start) | internal :8000 | `/api/v1/health` |
| worker | same image, `python -m app.worker` (agents + scheduler) | — | — |
| postgres | postgres:17 | internal | `pg_isready` |
| redis | redis:7-alpine | internal | `redis-cli ping` |

Scale workers: `docker compose -f AMY-Deployment/docker/docker-compose.yml up -d --scale worker=3`.
Stage/prod must set `SECRET_KEY` and `POSTGRES_PASSWORD` (see `environments/<env>/.env.example`).

Settings come from your shell or `AMY-Deployment/docker/.env` (gitignored).
Copy `environments/dev/.env.example` to start. Leave `MOCK_MODE=true` to run
without keys.

## Environments

| Env | Override | Secrets source |
|---|---|---|
| dev | `environments/dev/docker-compose.override.yml` | `amy-dev-env` Jenkins secret file |
| stage | `environments/stage/docker-compose.override.yml` | `amy-stage-env` |
| prod | `environments/prod/docker-compose.override.yml` | `amy-prod-env` |

## CI/CD

- Jenkins pipeline: `jenkins/Jenkinsfile`. Setup: `deployment-docs/JENKINS_SETUP.md`.
- Branch flow: `deployment-docs/BRANCHING_STRATEGY.md`.
- Deploy script: `scripts/deploy.sh <env> <host> <tag> <env-file>`.
- Health wait: `scripts/healthcheck.sh [url]`.

## Windows helpers

`scripts/windows/setup.bat` installs backend and frontend dependencies.
`start_amy.bat` opens both dev servers. `stop_amy.bat` stops them.

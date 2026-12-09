# Monitoring

Status: basic health checks only. Metrics, log shipping and alerting are **planned**.

## What exists

| Check | Where |
|---|---|
| Backend health `GET /api/v1/health` (status, mock mode, AI configured or not, no vendor name) | Docker `HEALTHCHECK`, compose `depends_on: service_healthy` |
| Frontend `GET /healthz` (nginx) | Docker `HEALTHCHECK` |
| Postgres `pg_isready` | compose healthcheck |
| Post-deploy wait | `../scripts/healthcheck.sh` |

Logs go to stdout (`docker compose logs -f backend`). Prompts, model output
and keys are never logged.

## Planned

* Prometheus metrics endpoint (request latency, AI call duration, error codes)
* Central logs (Loki or ELK)
* Alerts on health failures, `AI_*` error rates and failed scheduled publishes

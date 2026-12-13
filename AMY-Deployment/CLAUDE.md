# CLAUDE.md — AMY-Deployment

Docker images, compose stack, nginx, per-environment config, Jenkins CI/CD and
deploy scripts. Architecture: `../AMY-A&D/deployment/DEPLOYMENT_ARCHITECTURE.md`.

## Layout

| Path | Purpose |
|---|---|
| `docker/backend/Dockerfile` | multi-stage Python 3.12 image, user uid 10001, healthcheck `/api/v1/health` |
| `docker/frontend/Dockerfile` | Node 22 build → `nginx-unprivileged` (uid 101, :8080), healthcheck `/healthz` |
| `docker/docker-compose.yml` | postgres + redis + backend (migrations on start) + worker + frontend; only :8080 published |
| `docker/backend/entrypoint.sh` | `RUN_MIGRATIONS=true` → `alembic upgrade head`, then the command |
| `nginx/default.conf` | SPA + reverse proxy `/api/` and `/ws` to `backend:8000`, security headers |
| `environments/<dev|stage|prod>/` | `.env.example` templates + compose overrides |
| `jenkins/Jenkinsfile` | multibranch pipeline; `jenkins/scripts/*.sh` stage scripts |
| `scripts/deploy.sh`, `healthcheck.sh`, `local-up.sh` | SSH + compose deploy, health wait, local start |
| `scripts/windows/` | Windows setup/start/stop helpers for local dev |
| `monitoring/` | health/monitoring notes |
| `environments/gpu/` | GPU server: `docker-compose.gpu.yml` (Ollama + ComfyUI containers, no published model ports, frontend on 127.0.0.1) + `.env.example` |
| `docker/comfyui/Dockerfile` | ComfyUI image for the GPU server (non-root, checkpoints mounted) |
| `environments/aamy/.env.example` + `scripts/windows/make_live_env.ps1` | app.aamy.online on the owner's PC (fills secrets locally into `docker/.env`) |
| `docs/GO_LIVE_AAMY_ONLINE.md` | go live: aamy.online website on Cloudflare Pages, app.aamy.online via Cloudflare Tunnel |
| `docs/AWS_EC2_HOSTING.md` + `scripts/aws/` | app.aamy.online on one AWS EC2 GPU instance: `setup_server.sh` (GPU check, Caddy HTTPS), `make_env.sh` (gpu `.env` with local random secrets) |
| `docs/GPU_SERVER_HOSTING.md` | hosting guide: server choice, NVIDIA toolkit, config, start, HTTPS, backups |
| `docs/LOCAL_AI_SETUP.md` | install the local models (Ollama, ComfyUI + SDXL-Lightning), GPU guide, Docker, hosting, troubleshooting |

## Commands (from repository root)

```bash
docker compose -f AMY-Deployment/docker/docker-compose.yml up --build     # http://localhost:8080
docker compose -f AMY-Deployment/docker/docker-compose.yml config --quiet # validate
docker compose -f AMY-Deployment/docker/docker-compose.yml down           # stop (keeps volumes)
```

Build context is the **repository root** (see `/.dockerignore`).

## Rules
* **No secrets** in Dockerfiles, compose, Jenkinsfile or scripts. Secrets come from
  env / `.env` (gitignored) / Jenkins credentials (`amy-registry`, `amy-deploy-ssh`,
  `amy-<env>-env`). Never `docker compose down -v` (deletes DB volume) without approval.
* Containers run as non-root; keep health checks.
* AI models run on the GPU host, reached via `host.docker.internal` (`extra_hosts`).
  Never publish Ollama/ComfyUI ports to the internet (no authentication).
* Production deploys only through the `prod` branch pipeline with manual approval.
  Never deploy to prod by hand without the owner's explicit approval.
* Validate compose changes with `docker compose ... config --quiet` for all three
  environment overrides and the GPU overlay (`--env-file environments/gpu/.env.example`); run `bash -n` on changed shell scripts.

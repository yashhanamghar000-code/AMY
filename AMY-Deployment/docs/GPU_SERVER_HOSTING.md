# Hosting AMY on a GPU server

This guide puts the whole of AMY on one rented or owned Linux machine with an
NVIDIA GPU: the web app, the database, the job queue **and** the local models
(Ollama for text, ComfyUI + SDXL-Lightning for images). Nobody's PC has to stay on.

> Status: the compose file is validated with `docker compose config`; it has
> **not** been started on a real GPU server yet. Do a test run before inviting
> customers. Production deploys still go through the `prod` pipeline with the
> owner's approval (see `deployment-docs/BRANCHING_STRATEGY.md`).

## 1. Pick a server

| GPU memory | What works | `GPU_SEQUENTIAL_LOADING` |
|---|---|---|
| 8 GB (e.g. RTX 4060) | everything, one model loaded at a time (slower switches) | `true` |
| 12 GB | qwen3:8b + SDXL-Lightning, occasional swaps | `true` |
| 16–24 GB (e.g. L4, A10, RTX 4090) | both models stay loaded: fastest | `false` |

Also: 8+ CPU cores, 32 GB RAM, 100 GB SSD (models ≈ 12 GB, plus images and
the database), Ubuntu 22.04/24.04. Any provider that rents NVIDIA GPU machines
with root access works; prefer one in the same region as your users.

## 2. Prepare the machine (once)

1. Install the NVIDIA driver (provider image or `ubuntu-drivers install`) and
   check `nvidia-smi` shows the card.
2. Install Docker Engine + the Compose plugin, then the **NVIDIA Container
   Toolkit** and run `sudo nvidia-ctk runtime configure --runtime=docker &&
   sudo systemctl restart docker`. Check:
   `docker run --rm --gpus all ubuntu nvidia-smi`.
3. Firewall: allow only SSH (22), HTTP (80) and HTTPS (443), e.g.
   `ufw allow 22,80,443/tcp && ufw enable`. Ollama (11434) and ComfyUI (8188)
   have **no authentication**: the compose file publishes no port for them, and
   the frontend listens on `127.0.0.1:8080` only.
4. Point a DNS name (e.g. `amy.example.com`) at the server.

## 3. Configure

```bash
git clone https://github.com/<owner>/AMY.git && cd AMY        # read access via a deploy key, not a token in the URL
cp AMY-Deployment/environments/gpu/.env.example AMY-Deployment/environments/gpu/.env
chmod 600 AMY-Deployment/environments/gpu/.env
```

Edit that `.env` **on the server** (it is gitignored, never commit it):

* `PUBLIC_APP_URL`, `CORS_ORIGINS`, the LinkedIn/Google redirect URIs → your domain.
* `POSTGRES_PASSWORD`, `SECRET_KEY` (`python3 -c "import secrets; print(secrets.token_urlsafe(48))"`),
  optional `ENCRYPTION_KEY`, LinkedIn/SMTP/Stripe values.
* `GPU_SEQUENTIAL_LOADING` from the table above; `COMFYUI_REF` = a ComfyUI
  release tag you have tested (the default `master` moves).
* Optional voice commands on the server: see `LOCAL_AI_SETUP.md` (faster-whisper
  is not in the default image; the browser's speech recognition is used otherwise).

## 4. Start

From the repository root:

```bash
docker compose --env-file AMY-Deployment/environments/gpu/.env \
  -f AMY-Deployment/docker/docker-compose.yml \
  -f AMY-Deployment/environments/gpu/docker-compose.gpu.yml up -d --build
```

The first start downloads qwen3:8b (~5 GB, service `ollama-pull`) and the
SDXL-Lightning checkpoint (~6.9 GB, service `comfyui-models`, resumable).
Follow it with `docker compose ... logs -f ollama-pull comfyui-models`.
The backend applies database migrations on start.

Keep **one** `worker` on a one-GPU server (do not `--scale worker=…`): AI jobs
then run one at a time and never fight over GPU memory.

## 5. HTTPS in front (aamy.online + app.aamy.online)

Two addresses on the same server:

| Address | Serves |
|---|---|
| `https://aamy.online` (and `www.`) | marketing website, `AMY-website/` (static files) |
| `https://app.aamy.online` | the AMY app (login, workspace, API, `/ws`) |

1. **DNS** (at your domain registrar): `A` records for `aamy.online`,
   `www.aamy.online` and `app.aamy.online` → the server's public IP.
2. **Caddy** (automatic Let's Encrypt certificates):
   ```bash
   sudo apt install -y caddy rsync
   sudo cp AMY-Deployment/caddy/Caddyfile /etc/caddy/Caddyfile
   sudo AMY-Deployment/scripts/deploy-website.sh      # copies AMY-website/ → /var/www/aamy.online
   sudo systemctl reload caddy
   ```
   Re-run `deploy-website.sh` after every website change (`git pull` first).
3. **App `.env`** (`AMY-Deployment/environments/gpu/.env`) — the app lives on the subdomain:
   ```
   PUBLIC_APP_URL=https://app.aamy.online
   CORS_ORIGINS=https://app.aamy.online
   COOKIE_SECURE=true
   LINKEDIN_REDIRECT_URI=https://app.aamy.online/api/v1/linkedin/oauth/callback
   GOOGLE_REDIRECT_URI=https://app.aamy.online/api/v1/auth/google/callback
   ```
   Register the same two redirect URIs in the LinkedIn and Google developer
   consoles, then restart with the `up -d` command from step 4.

WebSockets (`/ws`) pass through Caddy unchanged. The website's Log in button
opens `https://app.aamy.online/login`; `aamy.online/login` also redirects there.

## 6. Check it

1. `docker compose ... ps`: every service `healthy` (one-shot services `exited (0)`).
2. `docker compose ... exec ollama ollama list` shows `qwen3:8b`.
3. Sign in as a workspace admin → **Settings → AI models**: both models "ready".
4. Create a post and a poster on the **Create** page; watch `nvidia-smi` on the server.

## 7. Run it

* **Backups**: `docker compose ... exec postgres pg_dump -U amy amy > amy-$(date +%F).sql`
  daily, copied off the server; also back up the `amy_storage` volume (or use
  `STORAGE_BACKEND=s3`). Test a restore.
* **Updates**: `git pull`, then the `up -d --build` command again. Migrations run
  automatically. Never `docker compose down -v` (it deletes the database volume).
* **Logs**: `docker compose ... logs --tail 200 backend worker`. AMY never logs
  prompts, generated text or keys.
* **GPU time per month**: Settings → Usage by month (per workspace).
* **Cost**: a GPU server costs the same whether idle or busy; one 24 GB card
  serves many small workspaces because jobs are short and queued.

## 8. Troubleshooting

| Symptom | Fix |
|---|---|
| `could not select device driver "nvidia"` | NVIDIA Container Toolkit missing or Docker not restarted (step 2). |
| ComfyUI unhealthy, CUDA errors in its log | The driver is older than the image's CUDA build: update the driver or build with an older `PYTORCH_IMAGE` build arg. |
| "The graphics card ran out of memory" | `GPU_SEQUENTIAL_LOADING=true`, `IMAGE_RESOLUTION_SCALE=0.75`, keep one worker. |
| Images or posts never finish | `docker compose ... logs worker`; check the worker is running and Redis is healthy. |
| LinkedIn sign-in returns to localhost | Fix `LINKEDIN_REDIRECT_URI` and the redirect URL in the LinkedIn app settings. |

Note: the `ollama/ollama` image runs as root inside its container; it publishes
no port and only the backend and worker can reach it.

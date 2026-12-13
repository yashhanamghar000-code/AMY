# Go live: aamy.online (website) + app.aamy.online (app)

| Address | What | Runs on |
|---|---|---|
| `https://aamy.online` (+ `www`) | public website (`AMY-frontend/website`, static) | Cloudflare Pages (free, always on) |
| `https://app.aamy.online` | the AMY app: sign in, sign up, everything else | your GPU PC: Docker stack + Cloudflare Tunnel |

The tunnel gives the app HTTPS without opening ports on your router. Ollama
and ComfyUI stay private on the PC. **The app is only online while the PC is
on, awake and running Docker + the tunnel.** The website stays online anyway.

Order: 1 → 2 → 3 → 4 → 5. Steps 1 and 2 can wait on DNS, so start with them.

---

## 1. Put the domain on Cloudflare (DNS)

1. Create a free account at dash.cloudflare.com → **Add a domain** → `aamy.online` → Free plan.
2. Cloudflare shows two nameservers (like `xxx.ns.cloudflare.com`).
3. At the company where you bought `aamy.online`, open the domain's
   **Nameservers** setting, choose custom nameservers and enter those two. Save.
4. Wait until Cloudflare says the domain is **Active** (often 5–60 minutes,
   rarely up to 24 h). You get an e-mail.

## 2. Website on Cloudflare Pages

On your PC, in the AMY folder (PowerShell):

```powershell
git pull origin dev
cd AMY-frontend
npm ci
npm run website:build        # creates AMY-frontend\dist-website
```

Check it locally first (optional): `npm run website:dev` → http://127.0.0.1:5174

Upload:
1. Cloudflare dashboard → **Workers & Pages** → **Create** → **Pages** →
   **Upload assets** → project name `aamy` → drag the **contents of**
   `dist-website` (or the folder) → **Deploy**. You get `aamy.pages.dev`.
2. Project → **Custom domains** → add `aamy.online`, then add `www.aamy.online`.
   Cloudflare creates the DNS records itself once the domain is Active.

To update the website later: build again and **Create new deployment** with the new `dist-website`.

The Sign in / Get started buttons go to `https://app.aamy.online/login` and `/signup`.
(For another address build with `VITE_APP_URL=https://… npm run website:build`.)

## 3. App stack on the PC (Docker Desktop)

1. Install **Docker Desktop for Windows** (WSL 2 backend), start it, wait for "Engine running".
2. Ollama and ComfyUI running as today (Docker reaches them at `host.docker.internal`).
3. In the AMY folder:

```powershell
powershell -ExecutionPolicy Bypass -File AMY-Deployment\scripts\windows\make_live_env.ps1
docker compose -f AMY-Deployment/docker/docker-compose.yml up --build -d
docker compose -f AMY-Deployment/docker/docker-compose.yml ps
```

`make_live_env.ps1` creates `AMY-Deployment\docker\.env` (gitignored) for
`https://app.aamy.online` with random `SECRET_KEY`, `ENCRYPTION_KEY` and
`POSTGRES_PASSWORD`. It never overwrites an existing file. **Back up that
file**: without it the database and stored LinkedIn tokens cannot be opened.

All services should be `healthy`/`running`. Test: http://localhost:8080 shows the AMY sign-in page.
(Signing in on `localhost` will not work in production mode: cookies are HTTPS-only. Use the real address after step 4.)

Notes:
* This is a new PostgreSQL database: accounts from your local SQLite test setup are not copied.
* Stop the dev servers (`start_backend.bat` / `npm run dev`) first; they are not needed.
* Never run `docker compose down -v` (it deletes the database volume).

## 4. Cloudflare Tunnel → app.aamy.online

1. Cloudflare dashboard → **Zero Trust** → **Networks** → **Tunnels** →
   **Create a tunnel** → **Cloudflared** → name `amy-pc` → Save.
2. Choose **Windows**, copy the install command it shows and run it in an
   **administrator** PowerShell (it installs `cloudflared` as a Windows service, so it starts with Windows).
   The tunnel token in that command is a secret: don't paste it in chats or commit it.
3. **Public hostname**: subdomain `app`, domain `aamy.online`,
   service type **HTTP**, URL `localhost:8080` → Save.
4. Open https://app.aamy.online → **Create account** → you are in.

## 5. Check list

- [ ] https://aamy.online shows the website, the office animates, **Sign in** opens the app.
- [ ] https://app.aamy.online/signup creates an account; sign out and sign in again works.
- [ ] Playground shows "connected" (live WebSocket).
- [ ] Create page: AI models show as available; a poster is made.
- [ ] Windows power settings: the PC does not sleep while plugged in.

## Later (not needed to go live)

* **LinkedIn publishing / Google sign-in:** in the LinkedIn / Google developer
  consoles set the redirect URLs to
  `https://app.aamy.online/api/v1/linkedin/oauth/callback` and
  `https://app.aamy.online/api/v1/auth/google/callback`, then put the client
  id/secret in `AMY-Deployment\docker\.env` and run the `up -d` command again.
* **E-mail** (invitations, password reset): fill the `SMTP_*` values the same way.
* **Privacy policy and terms** pages before inviting the public.
* For 24/7 uptime move the stack to a GPU server: `GPU_SERVER_HOSTING.md`.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `app.aamy.online` shows a Cloudflare 502/1033 | Docker stack not running or tunnel not connected: `docker compose … ps`; Zero Trust → Tunnels shows status |
| Sign-in "works" but you are logged out at once | You are on `http://` or `localhost`; use `https://app.aamy.online` |
| Playground "disconnected" | `CORS_ORIGINS` in `docker\.env` must be exactly `https://app.aamy.online`; then `up -d` |
| AI models "not available" | Ollama / ComfyUI not running on the PC |
| Website still old | Upload the new `dist-website` as a new deployment |

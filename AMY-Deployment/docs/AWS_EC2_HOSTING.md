# app.aamy.online on AWS (one EC2 GPU server)

Everything on one AWS GPU machine: web app, PostgreSQL, Redis, worker, Ollama
(text) and ComfyUI (images), with Caddy for HTTPS. The website (aamy.online)
stays on Cloudflare Pages (`GO_LIVE_AAMY_ONLINE.md` Part 2). General notes:
`GPU_SERVER_HOSTING.md`.

> Status: scripts are syntax-checked and the compose config is validated; this
> has not yet been started on a real AWS GPU instance. Test before inviting customers.

**Cost:** a GPU instance is billed per hour while running (g6.xlarge is roughly
US$0.8–1.3/hour depending on region, i.e. several hundred dollars a month if
always on), plus disk and the Elastic IP. Check the EC2 pricing page for your region
and set a budget alert (step A3). Stopping the instance stops the GPU charges.

## A. AWS account (once)
1. Create an AWS account; sign in to the console; region **Asia Pacific (Mumbai) ap-south-1** (top right), or the region closest to your users.
2. **GPU quota**: Service Quotas → AWS services → Amazon EC2 →
   "Running On-Demand G and VT instances" → Request increase → **8** (vCPUs).
   New accounts start at 0; approval takes minutes to a couple of days.
3. Billing → **Budgets** → Create budget → monthly cost budget with an e-mail alert.

## B. Launch the server
1. EC2 → **Launch instance**. Name `amy-server`.
2. AMI: search **"Deep Learning Base OSS Nvidia Driver GPU AMI (Ubuntu 22.04)"** (or 24.04), by Amazon
   (NVIDIA driver, Docker and the NVIDIA Container Toolkit included).
3. Instance type **g6.xlarge** (NVIDIA L4, 24 GB). If not offered in the region: **g5.xlarge** (A10G, 24 GB).
4. Key pair → Create new → `amy-key`, RSA, `.pem` → download and keep it safe.
5. Network settings → Edit → security group `amy-sg`, rules:
   SSH 22 from **My IP**; HTTP 80 from Anywhere; HTTPS 443 from Anywhere. Nothing else.
6. Storage: **150 GiB gp3**.
7. Launch. EC2 → Elastic IPs → **Allocate** → Actions → **Associate** with `amy-server`.
   Note this IP.

## C. DNS (Cloudflare)
1. If you created the Cloudflare Tunnel hostname `app` earlier: Zero Trust → Tunnels →
   `amy-pc` → Public hostnames → delete `app.aamy.online` (and stop/uninstall the tunnel on the PC).
2. Cloudflare → aamy.online → **DNS → Records → Add record**: Type **A**, Name `app`,
   IPv4 = the Elastic IP, Proxy status **DNS only** (grey cloud) → Save.

## D. Connect to the server (Windows PowerShell)
```powershell
icacls "$HOME\Downloads\amy-key.pem" /inheritance:r /grant:r "$($env:USERNAME):(R)"
ssh -i "$HOME\Downloads\amy-key.pem" ubuntu@<ELASTIC-IP>
```

## E. Get the code onto the server (read-only deploy key, no token)
```bash
ssh-keygen -t ed25519 -f ~/.ssh/amy_deploy -N "" -C amy-server
cat ~/.ssh/amy_deploy.pub
```
GitHub → the AMY repository → Settings → **Deploy keys** → Add deploy key →
title `amy-server`, paste the key, **leave "Allow write access" off** → Add.
```bash
printf 'Host github.com\n  IdentityFile ~/.ssh/amy_deploy\n  IdentitiesOnly yes\n' >> ~/.ssh/config
git clone -b dev git@github.com:yashhanamghar000-code/AMY.git && cd AMY
```

## F. Configure and start
```bash
bash AMY-Deployment/scripts/aws/make_env.sh app.aamy.online
sudo bash AMY-Deployment/scripts/aws/setup_server.sh app.aamy.online
newgrp docker
docker compose --env-file AMY-Deployment/environments/gpu/.env \
  -f AMY-Deployment/docker/docker-compose.yml \
  -f AMY-Deployment/environments/gpu/docker-compose.gpu.yml up -d --build
```
First start: 20–40 min (images build, ~12 GB of models download). Watch:
```bash
docker compose --env-file AMY-Deployment/environments/gpu/.env -f AMY-Deployment/docker/docker-compose.yml \
  -f AMY-Deployment/environments/gpu/docker-compose.gpu.yml logs -f ollama-pull comfyui-models
```
`make_env.sh` writes `environments/gpu/.env` (mode 600, gitignored) with random
secrets. Copy it to your PC as a backup (it opens the database):
```powershell
scp -i "$HOME\Downloads\amy-key.pem" ubuntu@<ELASTIC-IP>:~/AMY/AMY-Deployment/environments/gpu/.env "$HOME\Documents\amy-server.env"
```

## G. Check
1. `docker compose … ps`: services healthy; `ollama-pull` / `comfyui-models` exited (0).
2. `nvidia-smi` shows the L4/A10G.
3. https://app.aamy.online → Create account → Playground "connected".
4. Create page → AI models ready → make a poster.

## H. Run it
* Update: `cd ~/AMY && git pull && docker compose … up -d --build`.
* Save money: EC2 → Instances → **Stop** when not needed, **Start** later
  (everything comes back; the Elastic IP stays).
* Backups: GPU_SERVER_HOSTING.md §7. Never `docker compose down -v`.

| Problem | Fix |
|---|---|
| Launch error "VcpuLimitExceeded" | Quota from A2 not approved yet |
| `ssh` "UNPROTECTED PRIVATE KEY FILE" | Run the `icacls` line in D |
| `ssh` times out | Your IP changed: update the SSH rule in `amy-sg` to My IP |
| https not working | DNS record must be **DNS only** and point to the Elastic IP; `sudo journalctl -u caddy -n 50` |
| ComfyUI unhealthy, CUDA error | Driver/CUDA mismatch: `nvidia-smi`; see GPU_SERVER_HOSTING.md §8 |

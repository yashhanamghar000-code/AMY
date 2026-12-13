#!/usr/bin/env bash
# One-time setup of an AWS GPU server (Ubuntu, "Deep Learning Base OSS Nvidia
# Driver GPU AMI") for AMY: checks the GPU inside Docker, installs the Compose
# plugin if missing, and Caddy (automatic HTTPS) in front of 127.0.0.1:8080.
# Usage:  sudo bash AMY-Deployment/scripts/aws/setup_server.sh app.aamy.online
set -euo pipefail
DOMAIN="${1:?give the domain, e.g. app.aamy.online}"
[[ $EUID -eq 0 ]] || { echo "Run with sudo."; exit 1; }

echo "== GPU =="
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader \
  || { echo "No NVIDIA driver: use the Deep Learning Base OSS Nvidia Driver GPU AMI."; exit 1; }

echo "== Docker =="
command -v docker >/dev/null || { echo "Docker missing: use the Deep Learning Base GPU AMI."; exit 1; }
if ! docker compose version >/dev/null 2>&1; then
  echo "Installing the Docker Compose plugin..."
  apt-get update -y && apt-get install -y docker-compose-plugin || {
    mkdir -p /usr/local/lib/docker/cli-plugins
    curl -fsSL "https://github.com/docker/compose/releases/latest/download/docker-compose-linux-$(uname -m)" \
      -o /usr/local/lib/docker/cli-plugins/docker-compose
    chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
  }
fi
docker compose version
if ! docker run --rm --gpus all ubuntu:24.04 nvidia-smi -L; then
  echo "Docker cannot see the GPU: installing the NVIDIA Container Toolkit config..."
  nvidia-ctk runtime configure --runtime=docker && systemctl restart docker
  docker run --rm --gpus all ubuntu:24.04 nvidia-smi -L
fi
usermod -aG docker "${SUDO_USER:-ubuntu}" || true

echo "== Caddy (HTTPS) =="
if ! command -v caddy >/dev/null; then
  apt-get install -y debian-keyring debian-archive-keyring apt-transport-https curl gnupg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' \
    | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' \
    > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -y && apt-get install -y caddy
fi
cat > /etc/caddy/Caddyfile <<CADDY
$DOMAIN {
    reverse_proxy 127.0.0.1:8080
}
CADDY
systemctl enable caddy >/dev/null 2>&1 || true
systemctl reload caddy || systemctl restart caddy
echo "Done. Caddy serves https://$DOMAIN once DNS points here and AMY is running."
echo "Log out and back in (or run: newgrp docker) to use docker without sudo."

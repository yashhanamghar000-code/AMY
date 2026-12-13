#!/usr/bin/env bash
# Creates AMY-Deployment/environments/gpu/.env for a domain (default app.aamy.online)
# from the GPU template, with random POSTGRES_PASSWORD, SECRET_KEY and ENCRYPTION_KEY.
# Secrets are written only to that gitignored file (mode 600) and never printed.
# Usage (repository root, on the server):  bash AMY-Deployment/scripts/aws/make_env.sh [domain]
set -euo pipefail
DOMAIN="${1:-app.aamy.online}"
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
TEMPLATE="$ROOT/AMY-Deployment/environments/gpu/.env.example"
TARGET="$ROOT/AMY-Deployment/environments/gpu/.env"

if [[ -e "$TARGET" && "${FORCE:-}" != "1" ]]; then
  echo "environments/gpu/.env already exists; keeping it (its secrets open your database)."
  echo "Only for a brand-new database: FORCE=1 bash $0 $DOMAIN"
  exit 0
fi

umask 077
python3 - "$TEMPLATE" "$TARGET" "$DOMAIN" <<'PY'
import base64, secrets, sys
template, target, domain = sys.argv[1:4]
values = {
    "POSTGRES_PASSWORD": secrets.token_urlsafe(24),
    "SECRET_KEY": secrets.token_urlsafe(48),
    "ENCRYPTION_KEY": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
    # 24 GB GPU (g6/g5): both models stay loaded
    "GPU_SEQUENTIAL_LOADING": "false",
}
out = []
for line in open(template, encoding="utf-8").read().splitlines():
    key = line.split("=", 1)[0]
    if key in values and not line.startswith("#"):
        line = f"{key}={values[key]}"
    out.append(line.replace("https://amy.example.com", f"https://{domain}"))
open(target, "w", encoding="utf-8").write("\n".join(out) + "\n")
PY
chmod 600 "$TARGET"
echo "Created AMY-Deployment/environments/gpu/.env for https://$DOMAIN (secrets filled, not shown)."

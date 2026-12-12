#!/usr/bin/env bash
# Publish the static marketing site (AMY-website/) to the folder Caddy serves.
# Run on the server from the repository root:  sudo AMY-Deployment/scripts/deploy-website.sh
set -euo pipefail
SRC="$(cd "$(dirname "$0")/../.." && pwd)/AMY-website/"
DEST="${WEBSITE_ROOT:-/var/www/aamy.online}"
mkdir -p "$DEST"
rsync -a --delete --exclude 'README.md' "$SRC" "$DEST/"
chmod -R a+rX "$DEST"
echo "Website published to $DEST"

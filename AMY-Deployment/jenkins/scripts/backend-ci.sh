#!/usr/bin/env bash
# Backend quality gate: install, lint (new layers), tests. Runs in a throwaway container.
set -euo pipefail
cd "$(dirname "$0")/../../.."

docker run --rm -v "$PWD/AMY-backend:/src" -w /src python:3.12-slim bash -euo pipefail -c '
  python -m venv /tmp/venv
  /tmp/venv/bin/pip install -q -r requirements/dev.txt
  /tmp/venv/bin/ruff check app/ai app/core app/repositories app/api/v1/router.py app/main.py tests scripts
  mkdir -p reports
  /tmp/venv/bin/python -m pytest -q --junitxml=reports/junit.xml
'

# syntax=docker/dockerfile:1
# AMY backend image. Build context: repository root.
#   docker build -f AMY-Deployment/docker/backend/Dockerfile -t amy-backend .
# Secrets are NEVER baked in: pass them at runtime (env / secret files).

FROM python:3.12-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build
COPY AMY-backend/requirements ./requirements
RUN python -m venv /opt/venv \
 && /opt/venv/bin/pip install -r requirements/base.txt -r requirements/s3.txt


FROM python:3.12-slim AS runtime

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    MOCK_MODE=true \
    DB_AUTO_CREATE=false \
    STORAGE_PATH=/app/storage

# Unprivileged runtime user
RUN groupadd --system --gid 10001 amy \
 && useradd --system --uid 10001 --gid amy --home-dir /app --shell /usr/sbin/nologin amy

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY --chown=amy:amy AMY-backend/app ./app
COPY --chown=amy:amy AMY-backend/alembic ./alembic
COPY --chown=amy:amy AMY-backend/alembic.ini AMY-backend/seed.py AMY-backend/pyproject.toml ./
COPY --chmod=0755 AMY-Deployment/docker/backend/entrypoint.sh /usr/local/bin/amy-entrypoint
RUN mkdir -p /app/storage && chown amy:amy /app/storage

USER amy

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4).status == 200 else 1)"

ENTRYPOINT ["amy-entrypoint"]
# API (default). The worker runs the same image with: python -m app.worker
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]

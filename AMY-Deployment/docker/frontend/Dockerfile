# syntax=docker/dockerfile:1
# AMY frontend image (static build served by unprivileged nginx).
# Build context: repository root.
#   docker build -f AMY-Deployment/docker/frontend/Dockerfile -t amy-frontend .
# Only public VITE_* values may be passed as build args.

FROM node:22-alpine AS build

WORKDIR /src
COPY AMY-frontend/package.json AMY-frontend/package-lock.json ./
RUN npm ci

COPY AMY-frontend/ ./

ARG VITE_API_BASE_URL=/api/v1
ARG VITE_WS_URL=
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL \
    VITE_WS_URL=$VITE_WS_URL

RUN npm run build


FROM nginxinc/nginx-unprivileged:1.27-alpine AS runtime

# nginx-unprivileged runs as uid 101 and listens on 8080.
COPY AMY-Deployment/nginx/default.conf /etc/nginx/conf.d/default.conf
COPY --from=build /src/dist /usr/share/nginx/html

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://127.0.0.1:8080/healthz >/dev/null || exit 1

# syntax=docker/dockerfile:1
# The split deployment uses the same build stages as the all-in-one image.
# Build the pinned upstream MinIO source without relying on retired binary URLs.
FROM golang:1.27.5-alpine AS proxy-build
WORKDIR /src
COPY apps/proxy/go.mod apps/proxy/main.go ./
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /plane-proxy .

FROM alpine:3.23 AS proxy
COPY --from=proxy-build /plane-proxy /usr/local/bin/plane-proxy
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/plane-proxy"]

FROM golang:1.27.5-bookworm AS storage-build
WORKDIR /src
# RELEASE.2025-10-15T17-29-55Z
RUN git init -q && git remote add origin https://github.com/minio/minio.git && \
    git fetch --depth 1 origin 9e49d5e7a648f00e26f2246f4dc28e6b07f8c84a && \
    git checkout --detach FETCH_HEAD && \
    CGO_ENABLED=0 go build -p 2 -trimpath \
    -ldflags '-s -w -X github.com/minio/minio/cmd.Version=2025-10-15T17:29:55Z -X github.com/minio/minio/cmd.ReleaseTag=RELEASE.2025-10-15T17-29-55Z' -o /minio .

FROM debian:bookworm-slim AS minio
COPY --from=storage-build /minio /usr/local/bin/minio
RUN apt-get update && apt-get install -y --no-install-recommends util-linux \
    && rm -rf /var/lib/apt/lists/* && useradd -u 10001 -m plane
COPY --chmod=755 deployments/aio/data-user.sh /usr/local/bin/data-user
ENTRYPOINT ["data-user", "/data", "minio", "server", "/data"]

FROM node:24-bookworm-slim AS frontend
WORKDIR /app
RUN npm install --global pnpm@8.15.9
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml .npmrc turbo.json ./
COPY packages/ packages/
COPY apps/ apps/
RUN pnpm install --frozen-lockfile
ARG NEXT_PUBLIC_API_BASE_URL
ARG NEXT_PUBLIC_ENABLE_SENTRY
ARG NEXT_PUBLIC_SENTRY_DSN
ARG NEXT_PUBLIC_SENTRY_ENVIRONMENT
ARG NEXT_PUBLIC_DEPLOY_URL
ARG NEXT_PUBLIC_POSTHOG_ENABLED
ARG NEXT_PUBLIC_CRISP_ID
ARG NEXT_PUBLIC_ENABLE_SESSION_RECORDER
ARG NEXT_PUBLIC_SESSION_RECORDER_KEY
ARG NEXT_PUBLIC_PLAUSIBLE_DOMAIN
ARG NEXT_PUBLIC_WEB_URL
ENV NEXT_PUBLIC_DEPLOY_WITH_NGINX=1 TURBO_TELEMETRY_DISABLED=1

FROM frontend AS web-dev
RUN pnpm exec turbo run build --filter=web^...
EXPOSE 3000
CMD ["pnpm", "--filter", "web", "dev", "--host", "0.0.0.0"]

FROM frontend AS space-dev
RUN pnpm exec turbo run build --filter=space^...
EXPOSE 4000
CMD ["pnpm", "--filter", "space", "dev", "--host", "0.0.0.0"]

FROM frontend AS web-build
RUN pnpm exec turbo run build --filter=web

FROM frontend AS space-build
RUN pnpm exec turbo run build --filter=space

FROM nginxinc/nginx-unprivileged:stable-alpine AS static-server
COPY apps/proxy/spa-locations.conf /etc/nginx/spa-locations.conf
COPY apps/proxy/spa.conf /etc/nginx/conf.d/default.conf
EXPOSE 3000

FROM static-server AS web
COPY --from=web-build /app/apps/web/dist/ /srv/plane/

FROM static-server AS space
COPY --from=space-build /app/apps/space/dist/ /srv/plane/spaces/

FROM python:3.12-slim-bookworm AS api
ENV PSYCOPG_IMPL=binary PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DJANGO_SETTINGS_MODULE=plane.settings.production POSTGRES_USER=plane POSTGRES_DB=plane \
    USE_MINIO=1 AWS_S3_BUCKET_NAME=uploads
WORKDIR /code
COPY apiserver/requirements.txt .
COPY apiserver/requirements ./requirements
RUN sed -i '/^psycopg-c==/d' requirements/base.txt \
    && pip install --no-cache-dir --compile setuptools==80.9.0 -r requirements.txt \
    && useradd -u 10001 -m plane
COPY apiserver/manage.py apiserver/package.json ./
COPY apiserver/plane ./plane
COPY apiserver/templates ./templates
COPY apiserver/bin ./bin
RUN chmod +x ./bin/takeoff
COPY deployments/aio/services.py /opt/plane/services.py
USER plane
CMD ["python", "/opt/plane/services.py", "api"]

FROM api AS aio
USER root
RUN mkdir -p /etc/postgresql-common && echo 'create_main_cluster = false' > /etc/postgresql-common/createcluster.conf \
    && apt-get update && apt-get install -y --no-install-recommends \
       postgresql-15 redis-server supervisor nginx util-linux \
    && rm -rf /var/lib/apt/lists/*
ENV PATH="/usr/lib/postgresql/15/bin:${PATH}" PGDATA=/data/pgdata \
    POSTGRES_HOST=127.0.0.1 AWS_S3_ENDPOINT_URL=http://127.0.0.1:9000 \
    GUNICORN_HOST=127.0.0.1
COPY --from=storage-build /minio /usr/local/bin/minio
COPY --from=proxy-build /plane-proxy /usr/local/bin/plane-proxy
COPY --from=web-build /app/apps/web/dist/ /srv/plane/
COPY --from=space-build /app/apps/space/dist/ /srv/plane/spaces/
COPY apps/proxy/spa-locations.conf /etc/nginx/spa-locations.conf
COPY deployments/aio/ /opt/plane/
COPY deployments/snapshot.py /opt/plane/snapshot.py
COPY --chmod=755 deployments/aio/data-user.sh /usr/local/bin/data-user
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=10s --start-period=180s CMD ["python", "/opt/plane/services.py", "check"]
ENTRYPOINT ["data-user", "/data", "sh", "/opt/plane/start.sh"]

# syntax=docker/dockerfile:1
# The split deployment uses the same build stages as the all-in-one image.
# Build the pinned upstream MinIO source without relying on retired binary URLs.
FROM golang:1.25-bookworm AS storage-build
WORKDIR /src
ADD --checksum=sha256:be6d0bd3696c3a13a35f02d3a0280b64319c67918b4501c5c3d87f96d000085c https://codeload.github.com/minio/minio/tar.gz/refs/tags/RELEASE.2025-10-15T17-29-55Z /tmp/minio.tar.gz
RUN tar xzf /tmp/minio.tar.gz --strip-components=1 && \
    CGO_ENABLED=0 go build -p 2 -tags kqueue -trimpath \
    -ldflags '-s -w -X github.com/minio/minio/cmd.Version=2025-10-15T17:29:55Z -X github.com/minio/minio/cmd.ReleaseTag=RELEASE.2025-10-15T17-29-55Z' -o /minio .

FROM debian:bookworm-slim AS minio
COPY --from=storage-build /minio /usr/local/bin/minio
RUN useradd -u 10001 -m plane
COPY --chmod=755 deployments/aio/data-user.sh /usr/local/bin/data-user
ENTRYPOINT ["data-user", "/data", "minio", "server", "/data"]

FROM node:22-bookworm-slim AS node
ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /app

FROM node AS frontend
COPY package.json yarn.lock turbo.json ./
COPY packages/ packages/
COPY web/ web/
COPY space/ space/
ENV NEXT_PUBLIC_DEPLOY_WITH_NGINX=1 TURBO_TELEMETRY_DISABLED=1
RUN yarn install --frozen-lockfile --non-interactive --network-timeout 500000 && \
    yarn build --filter=web --filter=space --concurrency=1

FROM node AS web
COPY --from=frontend --chown=node:node /app/web/.next/standalone ./
COPY --from=frontend --chown=node:node /app/web/.next/static ./web/.next/static
COPY --from=frontend --chown=node:node /app/web/public ./web/public
ENV NODE_ENV=production HOSTNAME=0.0.0.0
USER node
CMD ["node", "web/server.js"]

FROM node AS space
COPY --from=frontend --chown=node:node /app/space/.next/standalone ./
COPY --from=frontend --chown=node:node /app/space/.next/static ./space/.next/static
COPY --from=frontend --chown=node:node /app/space/public ./space/public
ENV NODE_ENV=production HOSTNAME=0.0.0.0
USER node
CMD ["node", "space/server.js"]

FROM python:3.11-slim-bookworm AS api
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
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
COPY deployments/aio/services.py /opt/plane/services.py
USER plane
CMD ["python", "/opt/plane/services.py", "api"]

FROM api AS aio
USER root
RUN mkdir -p /etc/postgresql-common && echo 'create_main_cluster = false' > /etc/postgresql-common/createcluster.conf \
    && apt-get update && apt-get install -y --no-install-recommends \
       postgresql-15 redis-server nginx supervisor gettext-base libstdc++6 util-linux \
    && rm -rf /var/lib/apt/lists/*
ENV PATH="/usr/lib/postgresql/15/bin:${PATH}" PGDATA=/data/pgdata \
    POSTGRES_HOST=127.0.0.1 AWS_S3_ENDPOINT_URL=http://127.0.0.1:9000 \
    GUNICORN_HOST=127.0.0.1
COPY --from=storage-build /minio /usr/local/bin/minio
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=web --chown=plane:plane /app /opt/web
COPY --from=space --chown=plane:plane /app /opt/space
COPY deployments/aio/ /opt/plane/
COPY deployments/snapshot.py /opt/plane/snapshot.py
COPY --chmod=755 deployments/aio/data-user.sh /usr/local/bin/data-user
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=10s --start-period=180s CMD ["python", "/opt/plane/services.py", "check"]
ENTRYPOINT ["data-user", "/data", "sh", "/opt/plane/start.sh"]

FROM node:18.20.8-bookworm-slim AS tooling
WORKDIR /app
RUN npm install --global pnpm@8.15.9

FROM tooling AS builder
RUN npm install --global turbo@1.11.3
COPY . .
RUN turbo prune --scope=web --scope=space --docker

FROM tooling AS frontend
COPY .npmrc pnpm-workspace.yaml ./
COPY --from=builder /app/out/json/ .
COPY --from=builder /app/out/pnpm-lock.yaml ./pnpm-lock.yaml
ARG SENTRYCLI_CDNURL=https://github.com/getsentry/sentry-cli/releases/download
RUN pnpm install --frozen-lockfile
COPY --from=builder /app/out/full/ .
COPY turbo.json turbo.json
ARG NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
ENV NEXT_TELEMETRY_DISABLED=1 NEXT_PUBLIC_DEPLOY_WITH_NGINX=1
RUN pnpm build

FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /code
RUN apt-get update \
    && apt-get install -y --no-install-recommends nginx supervisor libstdc++6 \
    && rm -rf /var/lib/apt/lists/* /etc/nginx/sites-enabled/default
COPY --from=frontend /usr/local/bin/node /usr/local/bin/node
COPY apiserver/requirements.txt .
COPY apiserver/requirements ./requirements
RUN sed -i '/^psycopg-c==/d' requirements/base.txt \
    && pip install --no-cache-dir --compile setuptools==80.9.0 -r requirements.txt
RUN useradd --system --user-group --create-home captain && chown captain:captain /code
COPY --chown=captain:captain apiserver/manage.py apiserver/package.json ./
COPY --chown=captain:captain apiserver/plane ./plane
COPY --chown=captain:captain apiserver/templates ./templates
COPY --chown=captain:captain apiserver/bin ./bin

# Keep each traced dependency tree beside its corresponding standalone server.
COPY --from=frontend --chown=captain:captain /app/web/.next/standalone /srv/web/
COPY --from=frontend --chown=captain:captain /app/web/.next/static /srv/web/web/.next/static
COPY --from=frontend --chown=captain:captain /app/web/public /srv/web/web/public
COPY --from=frontend --chown=captain:captain /app/space/.next/standalone /srv/space/
COPY --from=frontend --chown=captain:captain /app/space/.next/static /srv/space/space/.next/static
COPY --from=frontend --chown=captain:captain /app/space/public /srv/space/space/public
COPY nginx/nginx-single-docker-image.conf /etc/nginx/conf.d/default.conf
COPY nginx/supervisor.conf /code/supervisor.conf
EXPOSE 80
CMD ["supervisord", "-c", "/code/supervisor.conf"]

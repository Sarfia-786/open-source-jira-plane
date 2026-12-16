FROM golang:1.27-alpine AS proxy-build
WORKDIR /src
COPY apps/proxy/go.mod apps/proxy/main.go ./
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /plane-proxy .

FROM node:24-bookworm-slim AS frontend
WORKDIR /app
COPY package.json yarn.lock turbo.json ./
COPY packages/ packages/
COPY apps/ apps/
RUN yarn install --frozen-lockfile --non-interactive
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
RUN yarn build --filter=web^...
EXPOSE 3000
CMD ["yarn", "workspace", "web", "dev", "--host", "0.0.0.0"]

FROM frontend AS space-dev
RUN yarn build --filter=space^...
EXPOSE 4000
CMD ["yarn", "workspace", "space", "dev", "--host", "0.0.0.0"]

FROM frontend AS web-build
RUN yarn build --filter=web

FROM frontend AS space-build
RUN yarn build --filter=space

FROM nginxinc/nginx-unprivileged:stable-alpine AS static-server
COPY apps/proxy/spa-locations.conf /etc/nginx/spa-locations.conf
COPY apps/proxy/spa.conf /etc/nginx/conf.d/default.conf
EXPOSE 3000

FROM static-server AS web
COPY --from=web-build /app/apps/web/dist/ /srv/plane/

FROM static-server AS space
COPY --from=space-build /app/apps/space/dist/ /srv/plane/spaces/

# Combined image. The API uses the same dependency setup as apiserver/Dockerfile.api.
FROM python:3.12-slim-bookworm AS combined
ENV PSYCOPG_IMPL=binary PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /code
RUN apt-get update && apt-get install -y --no-install-recommends nginx supervisor \
    && rm -rf /var/lib/apt/lists/* /etc/nginx/sites-enabled/default
COPY apiserver/requirements.txt .
COPY apiserver/requirements ./requirements
RUN sed -i '/^psycopg-c==/d' requirements/base.txt \
    && pip install --no-cache-dir --compile setuptools==80.9.0 -r requirements.txt
COPY apiserver/manage.py apiserver/package.json ./
COPY apiserver/plane ./plane
COPY apiserver/templates ./templates
COPY apiserver/bin ./bin
COPY --from=web-build /app/apps/web/dist/ /srv/plane/
COPY --from=space-build /app/apps/space/dist/ /srv/plane/spaces/
COPY apps/proxy/spa-locations.conf /etc/nginx/spa-locations.conf
COPY apps/proxy/spa.conf /etc/nginx/conf.d/plane.conf
COPY --from=proxy-build /plane-proxy /usr/local/bin/plane-proxy
ENV PROXY_PORT=80 WEB_UPSTREAM=http://127.0.0.1:3000 API_UPSTREAM=http://127.0.0.1:8000 SPACE_UPSTREAM=http://127.0.0.1:3000
COPY apps/proxy/supervisor.conf /code/supervisor.conf
EXPOSE 80
CMD ["supervisord", "-c", "/code/supervisor.conf"]

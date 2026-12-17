#!/usr/bin/env bash
set -euo pipefail
# Expose only the two built sites, as in the all-in-one static stage.
test -s apps/web/dist/index.html
test -s apps/space/dist/index.html
mkdir -p apps/web/dist/spaces
docker run --rm -d --name plane-check-web -p 127.0.0.1:3300:3000 \
    -v "$PWD/apps/web/dist:/srv/plane:ro" \
    -v "$PWD/apps/space/dist:/srv/plane/spaces:ro" \
    -v "$PWD/apps/proxy/spa.conf:/etc/nginx/conf.d/default.conf:ro" \
    -v "$PWD/apps/proxy/spa-locations.conf:/etc/nginx/spa-locations.conf:ro" \
    nginxinc/nginx-unprivileged:stable-alpine
# Docker can accept TCP before nginx starts. Only the readiness probe retries.
if ! curl --retry 15 --retry-all-errors --retry-delay 1 --max-time 3 --retry-max-time 30 \
    --fail --silent --show-error http://127.0.0.1:3300/ >/dev/null; then
    docker logs plane-check-web
    exit 1
fi
python -c 'from deployments.tests.docker_roundtrip import check_static_apps; check_static_apps(3300)'

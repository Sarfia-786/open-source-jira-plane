#!/usr/bin/env bash
set -euo pipefail
export AWS_ACCESS_KEY_ID=plane-ci
export AWS_S3_ENDPOINT_URL=http://127.0.0.1:19000
export AWS_S3_BUCKET_NAME=uploads
export AWS_REGION=us-east-1
export WEB_URL=http://127.0.0.1:18080
export USE_MINIO=1
AWS_SECRET_ACCESS_KEY="$(openssl rand -hex 24)"
export AWS_SECRET_ACCESS_KEY
trap 'docker rm -f storage-ci asset-proxy-ci >/dev/null 2>&1 || true' EXIT
docker build -t plane-storage:ci apps/storage
docker run -d --name storage-ci -p 127.0.0.1:19000:9000 \
  -e MINIO_ROOT_USER="$AWS_ACCESS_KEY_ID" -e MINIO_ROOT_PASSWORD="$AWS_SECRET_ACCESS_KEY" \
  plane-storage:ci server /data
docker build -t asset-proxy:ci apps/proxy
docker run -d --name asset-proxy-ci --network host -e PROXY_PORT=18080 \
  -e STORAGE_UPSTREAM="$AWS_S3_ENDPOINT_URL" asset-proxy:ci
for url in "$AWS_S3_ENDPOINT_URL/minio/health/ready" "$WEB_URL/healthz"; do
  curl --retry 15 --retry-delay 1 --retry-all-errors --max-time 4 --retry-max-time 35 --fail --silent --show-error "$url" >/dev/null
done
python ci/suites.py minio

#!/bin/sh
set -eu
umask 077
: "${SECRET_KEY:?}" "${POSTGRES_PASSWORD:?}" "${REDIS_PASSWORD:?}" "${AWS_ACCESS_KEY_ID:?}" "${AWS_SECRET_ACCESS_KEY:?}" "${WEB_URL:?}"
case "$REDIS_PASSWORD" in *[!a-zA-Z0-9]*) echo "Use alphanumeric Redis credentials" >&2; exit 1;; esac
export MINIO_ROOT_USER="$AWS_ACCESS_KEY_ID" MINIO_ROOT_PASSWORD="$AWS_SECRET_ACCESS_KEY"
export CORS_ALLOWED_ORIGINS="$WEB_URL" REDIS_URL="redis://:$REDIS_PASSWORD@127.0.0.1:6379/0"
export WEB_UPSTREAM=http://127.0.0.1:3000 SPACE_UPSTREAM=http://127.0.0.1:3000
export API_UPSTREAM=http://127.0.0.1:8000 STORAGE_UPSTREAM="$AWS_S3_ENDPOINT_URL"
export PROXY_EXTERNAL_SCHEME="${WEB_URL%%:*}"
case "$PROXY_EXTERNAL_SCHEME" in http|https) ;; *) exit 1;; esac

mkdir -p /data/redisdata /data/uploads
if [ ! -f "$PGDATA/PG_VERSION" ]; then
    # Build off to the side so an interrupted init cannot look like a valid cluster.
    if [ -e "$PGDATA" ] || [ -e /data/uploads/.minio.sys ] || [ -e /data/redisdata/appendonlydir ]; then
        echo "PostgreSQL cluster is missing from existing data. Check the volume before starting." >&2
        exit 1
    fi
    staging=$(mktemp -d /data/bootstrap.XXXXXXXX)
    initdb -D "$staging" -U plane --auth-local=scram-sha-256 --auth-host=scram-sha-256 \
        --pwfile=/dev/stdin --encoding=UTF8 --locale=C.UTF-8 <<EOF
$POSTGRES_PASSWORD
EOF
    pg_ctl -D "$staging" -o "-k '' -h 127.0.0.1" -w start
    PGPASSWORD="$POSTGRES_PASSWORD" createdb -h 127.0.0.1 -U plane plane
    pg_ctl -D "$staging" -m fast -w stop
    mv -T "$staging" "$PGDATA"
fi
chmod 0700 "$PGDATA"
printf 'requirepass %s\n' "$REDIS_PASSWORD" > /tmp/redis.conf
rm -f /tmp/worker.pid /tmp/beat.pid
exec supervisord -c /opt/plane/supervisord.conf

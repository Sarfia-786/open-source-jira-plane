#!/bin/sh
set -eu
# Docker bind mounts start as root. Kubernetes supplies a writable fsGroup.
export HOME=/home/plane
if [ "$(id -u)" = 0 ]; then
    chown plane:plane "$1"
    shift
    exec setpriv --reuid=plane --regid=plane --init-groups "$@"
fi
shift
exec "$@"

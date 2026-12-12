#!/bin/sh
set -eu
# Docker bind mounts start as root. Kubernetes supplies a writable fsGroup.
if [ "$(id -u)" = 0 ]; then
    chown plane:plane "$1"
    shift
    exec setpriv --reuid=plane --regid=plane --init-groups env HOME=/home/plane "$@"
fi
shift
exec "$@"

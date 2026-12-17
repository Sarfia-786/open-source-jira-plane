#!/bin/bash
# Generate matching MinIO and API credentials only when creating an installation.
set -eu
umask 077
repo=$(cd "$(dirname "$0")" && pwd)

if [[ ${1:-} == --selfhost ]]; then
    target=${2:-.env}
    if [[ -e "$target" ]]; then
        echo "Keeping existing $target" >&2
        exit 0
    fi
    # Publish only a complete configuration, without replacing another install.
    tmp=$(mktemp "$target.XXXXXX")
    trap 'rm -f "$tmp"' EXIT
    secret=$(openssl rand -hex 32)
    user=$(openssl rand -hex 10)
    password=$(openssl rand -hex 20)
    sed -e "s/^SECRET_KEY=.*/SECRET_KEY=$secret/" \
        -e "s/^AWS_ACCESS_KEY_ID=.*/AWS_ACCESS_KEY_ID=$user/" \
        -e "s/^AWS_SECRET_ACCESS_KEY=.*/AWS_SECRET_ACCESS_KEY=$password/" \
        -e "s/^MINIO_ROOT_USER=.*/MINIO_ROOT_USER=$user/" \
        -e "s/^MINIO_ROOT_PASSWORD=.*/MINIO_ROOT_PASSWORD=$password/" \
        "$repo/deploy/selfhost/variables.env" > "$tmp"
    ln "$tmp" "$target"
    exit 0
fi

cd "$repo"
# Keep custom credentials when just one of the local files needs recreating.
keys='^(AWS_ACCESS_KEY_ID|AWS_SECRET_ACCESS_KEY)='
if [[ ! -f .env || ! -f apiserver/.env ]]; then
    if [[ -f .env ]]; then
        storage=$(grep -E "$keys" .env)
    elif [[ -f apiserver/.env ]]; then
        storage=$(grep -E "$keys" apiserver/.env)
    else
        user=$(openssl rand -hex 10)
        password=$(openssl rand -hex 20)
        storage=$(printf 'AWS_ACCESS_KEY_ID=%s\nAWS_SECRET_ACCESS_KEY=%s' "$user" "$password")
    fi
    for file in .env apiserver/.env; do
        if [[ ! -f "$file" ]]; then
            grep -Ev "$keys" "$file.example" > "$file"
            printf '\n%s\n' "$storage" >> "$file"
            if [[ "$file" == apiserver/.env ]]; then
                secret=$(openssl rand -hex 32)
                printf 'SECRET_KEY=%s\n' "$secret" >> "$file"
            fi
        fi
    done
fi
if [[ ! -f apps/web/.env ]]; then
    cp apps/web/.env.example apps/web/.env
fi

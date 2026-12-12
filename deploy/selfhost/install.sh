#!/bin/bash

BRANCH=${BRANCH:-main}
REPO=https://github.com/Sarfia-786/open-source-jira-plane.git
PLANE_INSTALL_DIR="$PWD/plane-app"
if [[ "$BRANCH" != main ]]; then
    suffix=$(printf '%s' "$BRANCH" | sed 's@[/.]@-@g')
    PLANE_INSTALL_DIR="$PLANE_INSTALL_DIR-$suffix"
fi

function plane_compose() {
    PLANE_SOURCE_DIR="$PLANE_INSTALL_DIR/source" docker compose \
        --env-file "$PLANE_INSTALL_DIR/.env" \
        -f "$PLANE_INSTALL_DIR/docker-compose.yaml" "$@"
}

function download() {
    local source="$PLANE_INSTALL_DIR/source"
    local archive
    archive=$(mktemp -d "$PLANE_INSTALL_DIR/archive/setup.XXXXXX") || return 1

    if [[ -d "$source/.git" ]]; then
        git -C "$source" fetch --depth 1 "$REPO" "$BRANCH" &&
            git -C "$source" checkout --detach FETCH_HEAD || return 1
    else
        git clone --branch "$BRANCH" --single-branch --depth 1 "$REPO" "$source" || return 1
    fi

    if [[ -f "$PLANE_INSTALL_DIR/docker-compose.yaml" ]]; then
        cp "$PLANE_INSTALL_DIR/docker-compose.yaml" "$archive/" || return 1
    fi
    cp "$source/deploy/selfhost/docker-compose.yml" "$PLANE_INSTALL_DIR/docker-compose.yaml" || return 1

    if [[ -f "$PLANE_INSTALL_DIR/.env" ]]; then
        cp "$PLANE_INSTALL_DIR/.env" "$archive/" &&
            cp "$source/deploy/selfhost/variables.env" "$PLANE_INSTALL_DIR/variables-upgrade.env" || return 1
    else
        # Generate the signing key only on the initial installation.
        # Upgrades must preserve the key that encrypts instance settings.
        local secret
        secret=$(openssl rand -hex 32) || return 1
        (umask 077 && sed "s/^SECRET_KEY=$/SECRET_KEY=$secret/" \
            "$source/deploy/selfhost/variables.env" > "$PLANE_INSTALL_DIR/.env") || return 1
    fi

    plane_compose build || return 1
    echo "Built Open Source Jira Plane from $BRANCH."
    if [[ -f "$PLANE_INSTALL_DIR/variables-upgrade.env" ]]; then
        echo "Review variables-upgrade.env for new settings before starting the updated services."
    fi
}

mkdir -p "$PLANE_INSTALL_DIR/archive" || exit 1
while true; do
    echo
    echo "1) Install"
    echo "2) Start"
    echo "3) Stop"
    echo "4) Restart"
    echo "5) Upgrade"
    echo "6) Exit"
    read -r -p "Action [2]: " action || exit 0
    case "$action" in
        1) download || echo "Install failed." >&2 ;;
        2|"") plane_compose up -d --build ;;
        3) plane_compose down ;;
        4) plane_compose restart ;;
        5) download && plane_compose down || echo "Upgrade failed." >&2 ;;
        6) exit 0 ;;
        *) echo "Select an option from 1 to 6." >&2 ;;
    esac
done

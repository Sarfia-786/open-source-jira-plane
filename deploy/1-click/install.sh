#!/bin/bash
set -e

branch=${BRANCH:-main}
url="https://raw.githubusercontent.com/Sarfia-786/open-source-jira-plane/$branch/deploy/1-click/plane-app"
installer=$(mktemp)
trap 'rm -f "$installer"' EXIT
if command -v curl >/dev/null; then
    curl -fsSL -o "$installer" "$url"
else
    wget -q -O "$installer" "$url"
fi
sudo install -m 755 "$installer" /usr/local/bin/plane-app
BRANCH="$branch" plane-app --help

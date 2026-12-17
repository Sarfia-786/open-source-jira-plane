#!/usr/bin/env bash
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp -R apiserver/requirements "$tmp"
# Match the API Docker stage. psycopg-binary supplies the native implementation.
sed -i '/^psycopg-c==/d' "$tmp/requirements/base.txt"
python -m pip install --disable-pip-version-check 'setuptools==80.9.0' \
    -r "$tmp/requirements/test.txt" -r "$tmp/requirements/local.txt" \
    -r "$tmp/requirements/production.txt" -r apps/proxy/tests/requirements.txt \
    -r ci/tools.txt
python -m pip check

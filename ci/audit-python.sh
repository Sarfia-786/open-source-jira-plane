#!/usr/bin/env bash
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
python -m pip freeze > "$tmp/audit.txt"
grep '^psycopg-c==' apiserver/requirements/base.txt >> "$tmp/audit.txt"
python -m venv "$tmp/scanner"
"$tmp/scanner/bin/python" -m pip install pip-audit
"$tmp/scanner/bin/pip-audit" --disable-pip --no-deps -r "$tmp/audit.txt"

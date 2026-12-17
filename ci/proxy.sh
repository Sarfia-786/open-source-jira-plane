#!/usr/bin/env bash
set -euo pipefail
mkdir -p .quality
(
    cd apps/proxy
    test -z "$(gofmt -l .)"
    go vet ./...
    go test -race -count=1 -json -coverprofile=../../.quality/go.out ./... | tee ../../.quality/go-tests.jsonl
    go tool cover -func=../../.quality/go.out | tee ../../.quality/go-coverage.log
)
python - <<'PYTEST'
import json
from pathlib import Path

events = [json.loads(row) for row in Path(".quality/go-tests.jsonl").read_text().splitlines()]
passed = {e["Test"] for e in events if e["Action"] == "pass" and "Test" in e}
if any(e["Action"] == "skip" for e in events) or not {"TestBodyLimitBoundaries", "TestConcurrentSessionIsolation"} <= passed:
    raise SystemExit("Missing or skipped Go tests")
PYTEST
awk '/^total:/ {ok = $3+0 >= 63} END {exit !ok}' .quality/go-coverage.log
docker build -t plane-proxy:ci apps/proxy
docker run -d --name proxy-ci --health-interval=1s plane-proxy:ci
trap 'docker rm -f proxy-ci' EXIT
for attempt in {1..15}; do
    [ "$(docker inspect --format '{{.State.Health.Status}}' proxy-ci)" = healthy ] && break
    sleep 1
done
test "$(docker inspect --format '{{.State.Health.Status}}' proxy-ci)" = healthy
docker cp proxy-ci:/usr/local/bin/plane-proxy .quality/plane-proxy
PLANE_PROXY_BINARY="$PWD/.quality/plane-proxy" python ci/suites.py proxy

#!/usr/bin/env bash
set -euo pipefail
: "${DATABASE_URL:?use a disposable PostgreSQL database}"
: "${REDIS_URL:?use a disposable Redis database}"
: "${PLANE_TEST_WEB_URL:?start the production Web and Space builds}"
base=${1:?pass the base commit}
mkdir -p .quality
(
    cd apiserver
    python manage.py check
    python manage.py makemigrations --check --dry-run --noinput
    python manage.py migrate --noinput
    python manage.py shell -c "from plane.settings.redis import redis_instance; assert redis_instance().ping()"
)
python ci/suites.py django
(
    cd apiserver
    python -m coverage json --rcfile=../ci/coverage.ini -o ../.quality/api.json
    python -m coverage report --rcfile=../ci/coverage.ini --format=total
)
python ci/budgets.py "$base"

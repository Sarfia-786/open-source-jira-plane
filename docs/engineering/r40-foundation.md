# R40 Foundation

The workspace sidebar exposes **Feature roadmap** to active members and administrators. The route is `/<workspace>/r40-hub/`. It lists the 16 planned groups and enables a link only when the matching workspace page is in the production build. The 80 feature PRs need a handler, any required migrations, authorization and release evidence. A group card is not proof of delivery.

## Access and configuration

`GET /api/workspaces/<slug>/r40-hub/` returns the workspace slug, current role and the authorized feature IDs and slugs. The read-only endpoint uses Django sessions, an active Plane API key or a signed grant. The route selects the workspace. A personal key or session with multiple active memberships must identify a resource explicitly. A bound key cannot change workspaces. An active administrator who owns the workspace receives the owner role. Signed roles are intersected with live membership on every request. Credential ambiguity and malformed tokens fail with 401. Insufficient scope or role fails with 403. These responses are non-cacheable. Mutations in feature clients must use Plane's session and CSRF handling.

Configure a persistent `SECRET_KEY` on every API worker and use a dedicated `PLANE_R40_SIGNING_SECRET` from the secret manager for R40 issuance and verification. Use high-entropy random values. The existing minimum is 16 characters after trimming whitespace. In the absence of a dedicated value the verifier uses Django's secret. Rotate issuers and verifiers together, reissue affected grants, and plan any encrypted data migration under the existing key before rotation. Never commit real secrets.

Set `REDIS_URL` to the shared deployment. Namespace tokens by tenant and feature and circuit breakers by operation and tenant. Validate limits when configuring callers. A Redis connection failure must surface to the caller. Never allocate a replacement worker-local budget. Run the PostgreSQL migration below before enabling writes. No separate Redis service is required.

API-key activity records now store a keyed fingerprint and route template in place of credentials and user-supplied request text. Raw headers, query strings, user agents and bodies are excluded. Hub and AI endpoints are omitted. Historical records are unchanged. Restrict existing logs and plan a separate authorized retention and credential review. Consumers of the former raw token or literal URL must move to the new fields before rollout.

## Register a feature without modifying shared files

1. Add a module or package under `apiserver/plane/r40_isolated/features/fNN_name` with a typed `MANIFEST`. Use matching F01–F80 IDs, issue numbers, batch numbers, unique slugs and table names. Declare a nonempty `ROLES` tuple if access is narrower than member, admin and owner. Use only declarations at import time. A package with `ENABLED = True` is installed as a Django app, with its own `models.py` and `migrations/`. Use a package for persistent features. A single-file handler may use existing models through local imports. Do not apply raw DDL as a second migration system.
2. Implement `handle(*, principal, method, payload)` in the module or the package's `views.py`. Derive database filters from `principal.tenant_id`, enforce object-level access and reject invalid input with a public `FeatureError`. GET must be read-only. POST must return a small JSON receipt free of secrets and private record contents. Put external effects in a transactional outbox. A failed transaction must not trigger a provider request. Set `ENABLED = True` only with that contract in place. Invalid or duplicate declarations fail discovery. Enabled features without handlers fail URL checks.
3. Add `apps/web/components/r40-features/fNN_name.tsx` exporting the matching `FEATURE_ID` and named `R40FNNPanel` accepting `workspaceSlug`. The sidebar and `/<workspace>/r40-hub/?feature=R40-FNN` intersect the server catalog with the built panels. The server authorizes each request separately. Send requests through `/api/workspaces/<slug>/r40/<feature-slug>/`. Canonical and alias routes share the same handler. Use the workspace query parameter on those routes when the actor has multiple memberships. Normalize legacy non-API prefixes before deploying through the proxy.
4. Send JSON objects of at most 256 KiB and an opaque `Idempotency-Key` of 1–128 ASCII letters, digits, dots, underscores, colons or hyphens. Use fresh keys per action. The ledger stores a digest of the key. Actor, effective roles, feature and canonical payload must match for replay. A conflict returns 409. Unavailable Redis or database operations return 503. Retry rate-limited calls after backoff. Exercise duplicate submissions using independent connections as in `test_r40_registry.py`.

## Migration and recovery

Back up the tenant database. From `apiserver/`, run `python manage.py migrate --plan`, `python manage.py migrate --noinput` and `python manage.py migrate --check`. The initial migration creates `idempotency_keys` after `db.0062_reconcile_model_state`. Keep durable receipts for the lifetime of the workspace. Plan retention and monitor ledger growth before enabling high-volume workloads. To roll back, quiesce writers and restore the previous API and clients while retaining the table. Only reverse the initial migration on an unused deployment or after a verified backup and reconciliation of all outstanding retries. Dropping receipts can allow duplicate side effects.

## Verification and rollback

From the repository root use the clean services and environment in the [verification guide](verification.md). The browser suite needs both production clients and a disposable PostgreSQL database. Install the API dependencies with `bash ci/install-python.sh`. Use the focused dependency file in a separate Python environment.

```bash
python -m pip install -r apiserver/requirements/foundation-test.txt
export PYTHONPATH=apiserver:apiserver/tests/core_auth DJANGO_SETTINGS_MODULE=foundation_settings
export PLANE_FOUNDATION_REDIS_URL=redis://127.0.0.1:6379/15
python -m pytest apiserver/tests/core_auth -q --junitxml=/tmp/plane-foundation.xml
python scripts/ci/junit_to_foundation_report.py /tmp/plane-foundation.xml > /tmp/plane-foundation.json
node scripts/ci/verify-pr-evidence.mjs --test-report /tmp/plane-foundation.json
node --test scripts/ci/verify-pr-evidence.test.mjs
```

With the full API environment and `DJANGO_SETTINGS_MODULE=plane.settings.test`, run the following from `apiserver/` in addition to the normal release suite.

```bash
python manage.py test plane.tests.test_r40_foundation plane.tests.test_r40_access plane.tests.test_r40_registry plane.tests.test_r40_browser --noinput
```

Deploy API and workers first, then the version-matched Web and Space assets. Check one member, one demoted account, an unavailable API and a refresh. Monitor authorization errors, Redis latency and activity-log failures. If rollback is needed, remove access to the new route, restore the previous compatible clients and API together, and preserve the log-redaction fix. Leave child branches intact. Do not roll back by resetting shared history.

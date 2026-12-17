# Contributing to Plane

Search [existing issues](https://github.com/Sarfia-786/open-source-jira-plane/issues) before opening a [bug report or feature request](https://github.com/Sarfia-786/open-source-jira-plane/issues/new/choose). Include versions, a minimal reproduction, expected results and the actual failure. Never include private data. For roadmap work, check the claim instructions in [tracker #1](https://github.com/Sarfia-786/open-source-jira-plane/issues/1).

Read [standing issue #92](https://github.com/Sarfia-786/open-source-jira-plane/issues/92) and use [the PR template](.github/pull_request_template.md). See [setup](README.md), [configuration](ENV_SETUP.md), [deployments](deployments/README.md) and [quality controls](docs/engineering/controls.md). Edit the canonical guide in `docs/engineering/verification.md` and regenerate the copies here and in AGENTS.md with `python ci/guide.py --write`.

<!-- BEGIN mandatory verification -->

# Mandatory Feature Implementation, Testing & Verification Guide

This standing standard applies to every contributor, including automated tools and AI agents. Keep the guide issue open. The version on the default branch is authoritative. The repository contains the [verification guide](https://github.com/Sarfia-786/open-source-jira-plane/blob/main/docs/engineering/verification.md), [incident review](https://github.com/Sarfia-786/open-source-jira-plane/blob/main/docs/engineering/incidents.md) and [required PR template](https://github.com/Sarfia-786/open-source-jira-plane/blob/main/.github/pull_request_template.md).

## Required for every change

1. Read the full issue, comments, linked PRs, tracker and acceptance criteria. Respect existing claims. Record every observable requirement, forbidden behavior, dependency and unresolved question. Use one row per criterion in the PR. Resolve material ambiguity before declaring success.
2. Reproduce the starting behavior. Trace the actual route, user role, state store, service, serializer, authorization, persistence, jobs and deployment path as relevant. Search for alternate API versions, clients and consumers. Identify similar implementations and compatibility constraints.
3. Write an executable failure case first. Show the old failure and new pass with the same inputs. For new features demonstrate the missing behavior. For documentation or CI, exercise the documented command or a failing fixture. Never weaken an assertion to clear CI.
4. Implement the entire user journey. Check persisted state after reload, error recovery and downstream effects. Cover permitted and denied actions, empty or malformed data and boundary values. Validate real outputs and side effects. A successful response alone does not prove a write, isolation or delivery.
5. For every feature add meaningful unit, integration and end-to-end coverage at its actual boundaries. Use a focused unit test for each rule, at least one integration across affected components and a representative end-to-end user or operator task. Each bug needs a regression test. Isolate external providers with realistic contracts, exercise the real adapter and document any untested provider. Verify that the assertion fails when the rule is removed.
6. Review security, performance, resource use and backward compatibility for every change. Run relevant release builds, dependency audits, lint, formatting, type and static checks. Review all warnings. Verify upgrade, configuration and rollback instructions. Check docs and commands from a clean checkout.
7. Inspect the final diff against current main. Trace every new button, handler, API, flag, migration, environment key and error branch. Reject production fixture data, fixed success responses, empty handlers, TODO implementations, hidden retries, swallowed exceptions, skipped tests and checks that only assert their mocks. Include tests for the actual feature, not just its scaffolding.
8. Supply evidence in the PR template. Include the issue number, criteria, exact commands, expected and observed results, counts, machine or CI links, old failure, new pass, exclusions with reasons, remaining risk and rollback. Redact secrets, user data, session cookies and signed URLs. Do not tick a box for work that did not happen. Use a draft while any mandatory item is missing.
9. Reviewers independently reproduce the critical path and challenge the tests with a bad input or reverted fix. Verify the exact merge candidate, required checks and all acceptance rows. A green workflow alone cannot establish completeness. Block on missing evidence, regressions, conflicts, unexpected skips or unverified requirements.
10. After merge, check the resulting tree and main checks. Close only completed standalone issues. For a master tracker check only the exact completed feature line, preserve all other entries and verify the resulting diff. Never close a standing tracker or this guide via a closing keyword.

## Additional requirements by risk

| Trigger | Required evidence |
| --- | --- |
| HTTP, integrations or shared contracts | Verify method, authentication, CSRF, status, headers, types, required fields, redaction, pagination and compatibility for existing consumers. Exercise invalid payloads, provider errors, timeouts and idempotency. Compare legacy and versioned APIs. |
| Identity, tenant data or private files | Test owner, member, guest, viewer, wrong tenant, revoked membership and anonymous access. Verify direct bucket denial, signature expiry, proxy forwarding and cache policy. Ensure secrets never reach the client or logs. |
| UI or routing | Exercise production Web and Space at their real base paths. Check keyboard and touch, focus restoration, responsive layouts, refresh, Back, deep links, encoded and repeated filters, fragments, sign-in returns, loading, empty and error states. Fail on browser exceptions. |
| Database or serialized state | Apply migrations to an empty and existing database. Check drift, data preservation, indexes and compatibility with old readers. Exercise reversal on a disposable copy or demonstrate the restore plan for irreversible changes. |
| Transactions, caches, parallel requests or async work | Exercise simultaneous claims, conflicting writers, rollbacks, worker redelivery, cancellation and retry. Assert exactly-once effects where required. Use real PostgreSQL and Redis and run Go race detection. |
| Expensive code, imports, rendering or I/O | Compare identical before/after workloads with sizes and repetitions. Bound query counts, memory, payload, compressed output or throughput as relevant. Record distributions and explain noise. Reject unbounded growth. |
| Packaging, dependencies or infrastructure | Use a clean frozen install. Test supported OS and runtime versions, shipped images, environment variables, artifact contents, health probes, live browser assets and missing chunks. Back up and restore all stores in both deployment modes and verify private access afterwards. |
| CI, validation or tests themselves | Supply passing and intentionally failing cases. Verify failed, cancelled, skipped and missing jobs cannot satisfy the aggregate gate. Protect the trusted policy, workflow permissions, test discovery and coverage thresholds. |

Only genuinely unrelated cases may be marked inapplicable. Give a concrete reason in the PR. Missing tools, a blocked environment or an unrun applicable test are verification gaps.

## Reproducible local checks

Use Linux for the full suite, Git, Python 3.12, Node 24, pnpm 8.15.9, Go 1.27, Docker with Compose v2 and Helm 3. Use an isolated checkout. All database, object store and restore commands require disposable local instances. Never target an existing deployment.

```bash
git fetch origin main
export BASE="$(git merge-base HEAD origin/main)"
python3.12 -m venv .venv
source .venv/bin/activate
bash ci/install-python.sh
python -m playwright install --with-deps chromium
npm install --global pnpm@8.15.9
pnpm install --frozen-lockfile
python ci/suites.py policy
python ci/lint.py "$BASE"
python ci/suites.py node
pnpm audit --audit-level high
NEXT_PUBLIC_DEPLOY_WITH_NGINX=1 pnpm build
pnpm exec tsc -p apps/web --noEmit
pnpm exec tsc -p apps/space --noEmit
python ci/budgets.py bundles
bash ci/proxy.sh
python ci/suites.py storage
helm lint --strict deployments/helm
python ci/suites.py deploy
```

Use the production build above. From the repository root start both apps, PostgreSQL and Redis, then run browser, Django, API and coverage gates.

```bash
export PLANE_TEST_WEB_URL=http://127.0.0.1:3300
export PLANE_TEST_URL="$PLANE_TEST_WEB_URL"
export DJANGO_SETTINGS_MODULE=plane.settings.test PSYCOPG_IMPL=binary
export DATABASE_URL=postgresql://plane:plane@127.0.0.1:5432/plane
export REDIS_URL=redis://127.0.0.1:6379/0
docker run --rm -d --name plane-check-db -p 127.0.0.1:5432:5432 -e POSTGRES_USER=plane -e POSTGRES_PASSWORD=plane -e POSTGRES_DB=plane postgres:16-alpine
docker run --rm -d --name plane-check-cache -p 127.0.0.1:6379:6379 redis:7-alpine
bash ci/serve.sh
docker exec plane-check-db pg_isready -U plane
python ci/suites.py web
python ci/suites.py intake
bash ci/api.sh "$BASE"
bash ci/minio.sh
docker stop plane-check-web plane-check-db plane-check-cache
```

Wait for PostgreSQL readiness before starting the API checks. Use unique names or a fresh runner when ports are occupied. Verify each separate topology and the resolved dependency set.

```bash
bash ci/audit-python.sh
scratch="$(mktemp -d)"
python -m deployments.tests.docker_roundtrip "$scratch/aio" --aio
python -m deployments.tests.docker_roundtrip "$scratch/split"
git diff --check "$BASE"
```

Commit the proposed changes on a feature branch before checking the candidate diff. Copy the PR template to a file outside the repository, fill in the evidence and run the policy locally.

```bash
python ci/policy.py "$BASE" ../pr-body.md
```

The full suite may be distributed across clean CI jobs. Report which steps ran locally and which ran in CI. The reviewer must verify all applicable results before merge. Changes to the verification system itself require independent review against the trusted base, including deliberate failure cases.

<!-- END mandatory verification -->

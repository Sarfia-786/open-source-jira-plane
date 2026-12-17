# Verification controls and administration

Read [the feature standard](verification.md) and [the defect history](incidents.md). The standing guide is [issue #92](https://github.com/Sarfia-786/open-source-jira-plane/issues/92). Every pull request into main uses the same gate, including documentation, dependency and workflow changes.

## Before and after

| Area | Before this change | Required verification |
| --- | --- | --- |
| Trigger and outcome | Core jobs on every branch push and again on a PR. No final completeness check. | One build on the PR merge candidate and one confirmation on main. The always-running `Plane verification gate` requires all seven dependency groups to report success. Missing, cancelled, failed and skipped dependencies fail. |
| Django and database | 95 named tests, migrations applied, a configuration smoke check | Full discovery with a floor of 152, plus three explicit live MinIO cases. Check model drift, migrations, Redis, access boundaries, API schemas, query counts and live admin and public clients. PostgreSQL 14 on CI complements 16 in the local reproduction. |
| Clients | Node and selected Chromium tests against a Web preview on Linux | Seven navigation and 21 Web tests on Linux and Windows, both type checks, frozen production build, 20 Web and five Intake browser tests on Linux. Serve both artifacts through the production Nginx configuration. Exercise all 73 deep links, missing bundles, session redirects, focus and real publication and acceptance. |
| Proxy, packaging and recovery | Container routing checks and both restore topologies | Retain the six proxy, three storage and 13 deployment cases and both restores. Add Go format, vet, race checks, coverage, vulnerability checks, strict Helm lint and explicit missing-suite detection. |
| Static analysis and dependencies | Manual CodeQL for two languages on public repositories, npm and Python audits | Three CodeQL languages on PRs and main, including Go. Require readable SARIF and block high severity (7 or above) or error findings on changed files. Retain artifacts for inspection. Run pnpm audit with a ban on high, critical and new lower-severity findings, pip-audit against the installed environment plus the native driver, pip consistency and govulncheck. Check changed Python and JS/TS files with Ruff, ESLint and Prettier. Validate workflows, shell scripts and diff whitespace. |
| Coverage and performance | No enforced thresholds for these paths | Enforce the measured budgets below. Gate real test counts, TAP failures, TODOs, cancellations, skipped cases and incomplete output. Assert behavior separately. |
| Review integrity | Contributor descriptions and individual check names | Require an open linked issue, complete evidence sections, recorded commands, negative result, numbers and exact checklist. Inspect patches from the trusted base. Reject missing patches or truncated relevant diffs, test removal, obvious suppressions and common stubs. Require independent current-commit review of protected controls and destructive test edits. |
| Maintenance | Guidance, proposed code and workflows could drift | Check both permanent guide copies. Synchronize and verify the pinned issue on guide changes to main. CODEOWNERS routes sensitive changes. A ruleset is supplied separately and requires installation by an administrator. |

## Measurement boundaries

- Local combined API branch and line coverage increased from 59.11% to 59.93% during rollout. Enforce 59% overall and 80% of added executable lines in the API package, excluding migrations and tests. Zero changed executable lines is reported as 0/0. Require 95% for asset views, 100% for configuration views, 92% for Intake operations, 90% for sessions, 85% for instance validation and 100% for storage utilities.
- Enforce at least 63% Go statement coverage against 63.6% observed. The route helper requires 100% line, branch and function coverage. This metric covers `packages/navigation/routes.ts` only. Browser tests cover workflows without claiming a UI-wide percentage.
- Web JS measured 1,501,838 compressed bytes total and 531,813 for the largest chunk. Space measured 693,594 and 408,625. The respective gzip level 6 limits are 1,650,000 and 590,000 for Web and 770,000 and 455,000 for Space. These budgets and the public configuration query limit are reproducible proxies for cost. High-load changes require workload-specific benchmarks.
- New tests should increase the discovery floors as suites grow. Add routes to the inventory when adding files. Include new modules and critical behaviors in the coverage review. No threshold reduction or exclusion is a valid repair for a failing implementation.

The initial pnpm audit found 10 moderate and two low findings across eleven advisories. The protected [inventory](../../ci/dependency-baseline.json) records the exact package, version, severity and advisory. The check prints every finding and rejects new ones, missing audit data, suppressed results, severity increases and all high or critical results. Retire entries when dependencies are repaired. Do not add entries to make a change pass. The Go source and the packaged proxy binary are both scanned.

## Reproduce a decision

Use the [local setup](verification.md) and commit the candidate first. Additional checks can be run from the root with ShellCheck installed.

```bash
go install github.com/rhysd/actionlint/cmd/actionlint@v1.7.9
"$(go env GOPATH)/bin/actionlint"
shellcheck ci/*.sh
go install golang.org/x/vuln/cmd/govulncheck@v1.11.0
(cd apps/proxy && "$(go env GOPATH)/bin/govulncheck" ./...)
"$(go env GOPATH)/bin/govulncheck" -mode=binary .quality/plane-proxy
python ci/guide.py --check
python ci/suites.py policy
python ci/policy.py "$BASE" ../pr-body.md
```

To verify a negative case without modifying tracked files run `RESULTS='{"api":{"result":"skipped"}}' python ci/gate.py`. Expect a nonzero result. The policy tests also supply a complete dependency set and change one status at a time. Keep deliberate failures on drafts and remove only the temporary fault. Link red and corrected runs in the PR.

The local policy command checks the shape of the evidence and the diff. Only the trusted GitHub job checks actual issue and approval metadata. It reads the trusted default branch by SHA, treats PR strings as data and posts `Plane policy` against the head. The job has no reason to execute PR code. A control change or replacement of existing assertions requires a maintainer with write access other than the PR author to approve the latest commit. New reviews, dismissals, updates and evidence edits trigger a fresh evaluation. A new push invalidates prior approvals. A pending or absent status must never be accepted manually.

### Why the policy uses two events

The [initial metadata run](https://github.com/Sarfia-786/open-source-jira-plane/actions/runs/50132277651) was blocked by the public repository's default restriction on `pull_request_target`. A blocked trigger can produce zero check runs. Verify that the commit status itself exists on the current head. Leave the GitHub restriction in place.

The unprivileged `PR policy request` workflow validates the event identity on PR and review changes. It has no repository permissions and checks out no code. A separate `workflow_run` on main reads GitHub's run metadata, verifies the workflow path, repository, result and commit, then resolves the matching open PR into main. Absent fork associations use GitHub's commits API. Ambiguous matches fail. Only this trusted workflow can write the policy status among these jobs. It never consumes candidate artifacts, caches or scripts. Rerun the request after a transient error or update the evidence. For any new workflow deployment check the live status before relying on the rule.

## Activate the ruleset on main

After the workflows are on the default branch, use a trusted checkout of main and an authenticated GitHub CLI with repository administration write access and jq. Review `ci/main-rules.json` first. Ensure a second eligible reviewer is available. A solo owner cannot approve their own changes under this configuration.

```bash
bash ci/protect-main.sh
gh api repos/Sarfia-786/open-source-jira-plane/rules/branches/main
```

The script creates a named ruleset only if absent and checks both configuration and effective rules. It refuses to replace a conflicting policy. It requires an up-to-date PR, one independent approval, dismissal of stale reviews, approval of the last push, resolved discussions and both `Plane verification gate` and `Plane policy` from GitHub Actions. It denies force pushes and deletion, with no bypass actors. Retain stricter existing restrictions. Verify on a draft that an absent, unfinished or failing check prevents merging. A JSON file in Git cannot activate these settings. The default workflow token has no repository administration authority.

The automatically checked policy starts with PRs opened against a default branch containing the trusted workflow. Installing a new policy does not retroactively verify its own bootstrap. Keep issue #92 open. Edit `docs/engineering/verification.md`, run `python ci/guide.py --write`, inspect the two changed copies and check the synchronization job after merge.

## Remaining review responsibilities

A lexical screen cannot judge equivalence of two assertions, infer every hardcoded response, or know that evidence is truthful. Review the requirement mapping, challenge the tests with a bad implementation, check alerts outside changed paths, and inspect changes to build tools and workflows. Administrative access to settings and trusted workflow edits remain security boundaries. No automated result alone proves complete feature correctness.

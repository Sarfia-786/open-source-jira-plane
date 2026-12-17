## Issue
Refs #NN

## Acceptance evidence
- Criterion → user-visible result → executable test and assertion (repeat for every requirement)

## Verification log
- Command → observed result and count → link to reproducible output or CI run
- Regression → failing behavior on the old revision and passing behavior on this revision

## Risks and exclusions
- Applicable risks, measurements, compatibility and rollback. Explain each inapplicable check.

## Required checklist
- [ ] I read the issue, comments, acceptance criteria and relevant architecture.
- [ ] I mapped each criterion to observable behavior and concrete evidence.
- [ ] I added meaningful tests, including negative cases and a regression reproduction.
- [ ] I exercised real dependencies and the release path where applicable.
- [ ] I verified performance, permissions, compatibility, failure handling and concurrency risks.
- [ ] I ran the documented checks and reported all failures, skips and exclusions.
- [ ] I reviewed the final diff, documentation and rollout or rollback steps.
- [ ] I preserved verification controls and removed stubs, secrets and temporary overrides.

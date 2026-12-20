import assert from "node:assert/strict";
import test from "node:test";
import {
  validateDiff,
  validatePrBody,
  validateTestReport,
} from "./verify-pr-evidence.mjs";

const VALID_PR_BODY = `
## Issue
Part of #87 (R40-F01..R40-F05)

## Acceptance evidence
Implemented all 4 vertical layers for R40-F01 through R40-F05 with real Django ORM models, SQL migrations, SHA-256/HMAC-SHA256 crypto, fail-closed auth guard, and mounted React CRUD UI.

## Verification log
Before-fix negative check failed with 401/403 as expected on spoofed headers and unauthenticated requests.
\`pytest tests/core_auth tests/r40_batch1\` -> 250 passed, 0 failed, 0 skipped.

## Risks and exclusions
PostgreSQL live migration execution requires staging DATABASE_URL; verified locally against SQLite DDL and Django migration check.

## Required checklist
- [x] Positive and negative tests added and passing
- [x] Zero skipped tests or placeholder hashes
`;

test("validatePrBody passes valid PR body referencing Part of #87", () => {
  const errors = validatePrBody(VALID_PR_BODY);
  assert.deepEqual(errors, []);
});

test("validatePrBody rejects Closes #87 on master tracker", () => {
  const bad = VALID_PR_BODY.replace("Part of #87", "Closes #87");
  const errors = validatePrBody(bad);
  assert.ok(errors.some((e) => e.includes("#87")));
});

test("validatePrBody rejects unchecked checklist item", () => {
  const bad = VALID_PR_BODY.replace("- [x] Zero skipped", "- [ ] Zero skipped");
  const errors = validatePrBody(bad);
  assert.ok(errors.some((e) => e.includes("unchecked")));
});

test("validatePrBody rejects missing negative-case proof", () => {
  const bad = VALID_PR_BODY.replace(
    "Before-fix negative check failed with 401/403 as expected on spoofed headers and unauthenticated requests.",
    "All green on first attempt."
  );
  const errors = validatePrBody(bad);
  assert.ok(errors.some((e) => e.includes("negative-case")));
});

test("validateDiff passes clean production diff", () => {
  const diff = [
    "+++ b/apiserver/plane/r40_batch1/views.py",
    "@@ -0,0 +1,3 @@",
    "+import hashlib",
    "+digest = hashlib.sha256(b'payload').hexdigest()",
  ].join("\n");
  assert.deepEqual(validateDiff(diff), []);
});

test("validateDiff rejects spoofable x-actor-roles header in API handler", () => {
  const diff = [
    "+++ b/apiserver/plane/r40_batch1/views.py",
    "@@ -0,0 +1,2 @@",
    "+role = request.headers.get('x-actor-roles')",
  ].join("\n");
  const errors = validateDiff(diff);
  assert.ok(errors.some((e) => e.includes("Spoofable")));
});

test("validateDiff rejects FNV-1a and MD5 placeholder hashes in source", () => {
  const diff = [
    "+++ b/apiserver/plane/r40_batch1/service.py",
    "@@ -0,0 +1,2 @@",
    "+sig = hashlib.md5(data).hexdigest()",
  ].join("\n");
  const errors = validateDiff(diff);
  assert.ok(errors.some((e) => e.includes("Non-cryptographic")));
});

test("validateDiff rejects hidden test skip or continue-on-error", () => {
  const diff = [
    "+++ b/.github/workflows/ci.yml",
    "@@ -1,1 +1,2 @@",
    "+    continue-on-error: true",
  ].join("\n");
  const errors = validateDiff(diff);
  assert.ok(errors.some((e) => e.includes("Hidden bypass")));
});

test("validateTestReport passes non-empty 100% passing report", () => {
  assert.deepEqual(
    validateTestReport({ total: 42, passed: 42, failed: 0, skipped: 0 }),
    []
  );
});

test("validateTestReport rejects empty, failing, or skipped reports", () => {
  assert.ok(
    validateTestReport({ total: 0, passed: 0, failed: 0, skipped: 0 }).length > 0
  );
  assert.ok(
    validateTestReport({ total: 10, passed: 9, failed: 1, skipped: 0 }).length > 0
  );
  assert.ok(
    validateTestReport({ total: 10, passed: 9, failed: 0, skipped: 1 }).length > 0
  );
});

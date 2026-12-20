import assert from "node:assert/strict";
import { test } from "node:test";
import { validateTestReport } from "./verify-pr-evidence.mjs";

const passing = { total: 11, passed: 11, failed: 0, skipped: 0 };

test("accepts all eleven passing tests", () => {
  assert.deepEqual(validateTestReport(passing), []);
});

test("fails closed on malformed counters", () => {
  for (const report of [
    null,
    {},
    { ...passing, failed: "0" },
    { ...passing, skipped: -1 },
  ]) {
    assert.ok(validateTestReport(report).length);
  }
});

test("rejects empty, incomplete, failing and skipped runs", () => {
  for (const report of [
    { ...passing, total: 0, passed: 0 },
    { ...passing, total: 10, passed: 10 },
    { ...passing, passed: 10, failed: 1 },
    { ...passing, passed: 10, skipped: 1 },
    { ...passing, failed: 1 },
  ]) {
    assert.ok(validateTestReport(report).length);
  }
});

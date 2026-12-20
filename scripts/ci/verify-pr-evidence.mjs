#!/usr/bin/env node
/**
 * Fail-closed PR Evidence, Diff & JSON Test Report Validator
 * Enforces Section 2 rules (a)-(g) for open-source-jira-plane.
 */

import fs from "node:fs";
import path from "node:path";

const MASTER_TRACKER_ISSUES = new Set([1, 87, 91, 92]);

const REQUIRED_SECTIONS = [
  "Issue",
  "Acceptance evidence",
  "Verification log",
  "Risks and exclusions",
  "Required checklist",
];

const PLACEHOLDER_RE =
  /\b(?:TODO|TBD|FIXME|pending|not run|not tested|placeholder)\b/i;

const AUTO_CLOSE_TRACKER_RE =
  /\b(?:close[sd]?|fix(?:es|ed)?|resolve[sd]?)\s+#(\d+)\b/gi;

const NEGATIVE_PROOF_RE =
  /(?:\b(?:rejected|before(?:-fix)?|reproduced|401|403|409|429|negative)\b|(?<!\b0\s)\bfail(?:ed|s|ure)\b)/i;

const HIDDEN_BYPASS_RE =
  /(?:\b(?:it|test|describe|suite)\.(?:skip|only|todo)\b|@?(?:unittest\.)?skip\b|pytest\.mark\.(?:skip|xfail)\b|\bcontinue-on-error:\s*true\b|\b(?:TODO|FIXME)\s*[:(])/;

const SPOOFABLE_HEADER_RE =
  /(?:headers\.get|META\.get|request\.headers|getHeader)\s*\(\s*["'](?:HTTP_)?(?:X[-_]ACTOR[-_]ROLES|X[-_]ACTOR[-_]PERMISSIONS|X[-_]ACTOR[-_]ID|x-actor-roles|x-actor-permissions|x-actor-id)["']/i;

const WEAK_HASH_RE =
  /(?:fnv1a|2166136261|16777619|hashlib\.md5|createHash\(\s*["']md5["']\s*\))/i;

const CODE_FILE_RE = /\.(?:py|ts|tsx|js|jsx|mjs|cjs|go|yml|yaml)$/;
const API_HANDLER_RE = /(?:views|routes|handlers|controllers|api)\b/i;
const TEST_FILE_RE = /(?:^|\/)(?:tests?\/|test_[^/]+\.py$|[^/]+\.(?:test|spec)\.[cm]?[jt]sx?$)/;
const GUARD_EXEMPT_RE =
  /(?:verify-pr-evidence|core_auth\/guard\.py|ci\/policy\.py|ci\/security\.py)/;

export function validatePrBody(bodyText) {
  const errors = [];
  if (!bodyText || typeof bodyText !== "string") {
    return ["PR body is empty or missing."];
  }
  const cleaned = bodyText.replace(/<!--[\s\S]*?-->/g, "").replace(/\r/g, "");
  const sectionMap = new Map();
  const headingMatches = [...cleaned.matchAll(/^## (.+)$/gm)];
  const headings = headingMatches.map((m) => m[1].trim());

  for (let i = 0; i < headingMatches.length; i++) {
    const start = headingMatches[i].index + headingMatches[i][0].length;
    const end =
      i + 1 < headingMatches.length ? headingMatches[i + 1].index : cleaned.length;
    sectionMap.set(headings[i], cleaned.slice(start, end).trim());
  }

  for (const req of REQUIRED_SECTIONS) {
    if (!sectionMap.has(req)) {
      errors.push(`Missing required PR template section: ## ${req}`);
    }
  }

  // (b) Block auto-closing master tracker issues
  for (const match of cleaned.matchAll(AUTO_CLOSE_TRACKER_RE)) {
    const issueNum = Number(match[1]);
    if (MASTER_TRACKER_ISSUES.has(issueNum)) {
      errors.push(
        `Forbidden auto-close keyword on master tracker issue #${issueNum}; use 'Part of #${issueNum}' or 'Refs #${issueNum}'.`
      );
    }
  }

  // (a) Unchecked checklist items
  if (/^- \[ \]/m.test(cleaned)) {
    errors.push("Required checklist contains unchecked items ('- [ ]').");
  }
  const checklist = sectionMap.get("Required checklist") || "";
  if (checklist && !/^- \[x\]/im.test(checklist)) {
    errors.push("Required checklist must contain completed '- [x]' items.");
  }

  // (a) Non-empty evidence sections with zero placeholders
  for (const sec of ["Acceptance evidence", "Verification log", "Risks and exclusions"]) {
    const content = sectionMap.get(sec) || "";
    if (content.length < 24 || PLACEHOLDER_RE.test(content)) {
      errors.push(`Section '## ${sec}' is incomplete or contains placeholder text.`);
    }
  }

  // (c) Negative-case / before-fix proof
  const verLog = sectionMap.get("Verification log") || "";
  if (verLog && !NEGATIVE_PROOF_RE.test(verLog)) {
    errors.push(
      "Verification log must include negative-case or before-fix failure proof."
    );
  }

  return errors;
}

export function validateDiff(diffText) {
  const errors = [];
  if (typeof diffText !== "string") {
    return ["Diff content must be a string."];
  }
  let currentFile = "";
  let lineNo = 0;

  for (const rawLine of diffText.split(/\r?\n/)) {
    if (rawLine.startsWith("+++ b/")) {
      currentFile = rawLine.slice(6).trim();
      lineNo = 0;
      continue;
    }
    if (rawLine.startsWith("@@ ")) {
      const m = rawLine.match(/\+(\d+)/);
      lineNo = m ? Number(m[1]) - 1 : 0;
      continue;
    }
    if (!rawLine.startsWith("+") || rawLine.startsWith("+++")) {
      continue;
    }
    lineNo += 1;
    const added = rawLine.slice(1);
    if (!CODE_FILE_RE.test(currentFile) || GUARD_EXEMPT_RE.test(currentFile)) {
      continue;
    }

    const isTest = TEST_FILE_RE.test(currentFile);

    // (d) Hidden test bypasses, continue-on-error: true, unresolved TODO/FIXME
    if (HIDDEN_BYPASS_RE.test(added)) {
      errors.push(
        `Hidden bypass or unresolved TODO/FIXME in ${currentFile}:${lineNo}: ${added.trim().slice(0, 80)}`
      );
    }

    // (e) Spoofable raw identity/role headers in non-test API handlers
    if (!isTest && API_HANDLER_RE.test(currentFile) && SPOOFABLE_HEADER_RE.test(added)) {
      errors.push(
        `Spoofable raw identity/role header read in ${currentFile}:${lineNo}: ${added.trim().slice(0, 80)}`
      );
    }

    // (f) Non-cryptographic placeholder hashes in non-test source files
    if (!isTest && WEAK_HASH_RE.test(added)) {
      errors.push(
        `Non-cryptographic placeholder hash in ${currentFile}:${lineNo}: ${added.trim().slice(0, 80)}`
      );
    }
  }
  return errors;
}

export function validateTestReport(reportObj) {
  const errors = [];
  if (!reportObj || typeof reportObj !== "object") {
    return ["Test report JSON is missing or invalid."];
  }

  // Support unified JSON format, pytest-json, vitest-json, and node:test JSON
  let total = 0;
  let passed = 0;
  let failed = 0;
  let skipped = 0;

  if (typeof reportObj.total === "number" && typeof reportObj.passed === "number") {
    total = reportObj.total;
    passed = reportObj.passed;
    failed = Number(reportObj.failed || 0);
    skipped = Number(reportObj.skipped || 0);
  } else if (reportObj.summary && typeof reportObj.summary.total === "number") {
    total = reportObj.summary.total;
    passed = Number(reportObj.summary.passed || 0);
    failed = Number(reportObj.summary.failed || 0);
    skipped = Number(reportObj.summary.skipped || 0);
  } else if (typeof reportObj.numTotalTests === "number") {
    total = reportObj.numTotalTests;
    passed = Number(reportObj.numPassedTests || 0);
    failed = Number(reportObj.numFailedTests || 0);
    skipped = Number(reportObj.numPendingTests || 0);
  } else {
    return ["Unrecognized JSON test report schema (missing total/summary/numTotalTests)."];
  }

  if (total <= 0) {
    errors.push(`Test report contains 0 tests (total=${total}).`);
  }
  if (failed > 0) {
    errors.push(`Test report contains ${failed} failing test(s).`);
  }
  if (skipped > 0) {
    errors.push(`Test report contains ${skipped} skipped test(s).`);
  }
  if (passed !== total) {
    errors.push(`Not all tests passed (passed=${passed}, total=${total}).`);
  }
  return errors;
}

function parseArgs(argv) {
  const args = { prBody: null, diff: null, testReports: [] };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === "--pr-body" && argv[i + 1]) {
      args.prBody = argv[++i];
    } else if (argv[i] === "--diff" && argv[i + 1]) {
      args.diff = argv[++i];
    } else if (argv[i] === "--test-report" && argv[i + 1]) {
      args.testReports.push(argv[++i]);
    }
  }
  return args;
}

function main() {
  const args = parseArgs(process.argv.slice(2));
  if (!args.prBody && !args.diff && args.testReports.length === 0) {
    console.error(
      "Usage: verify-pr-evidence.mjs [--pr-body <file>] [--diff <file>] [--test-report <file>...]"
    );
    process.exit(2);
  }

  const allErrors = [];

  if (args.prBody) {
    if (!fs.existsSync(args.prBody)) {
      allErrors.push(`PR body file not found: ${args.prBody}`);
    } else {
      allErrors.push(...validatePrBody(fs.readFileSync(args.prBody, "utf8")));
    }
  }

  if (args.diff) {
    if (!fs.existsSync(args.diff)) {
      allErrors.push(`Diff file not found: ${args.diff}`);
    } else {
      allErrors.push(...validateDiff(fs.readFileSync(args.diff, "utf8")));
    }
  }

  for (const reportPath of args.testReports) {
    if (!fs.existsSync(reportPath)) {
      allErrors.push(`Test report file not found: ${reportPath}`);
    } else {
      try {
        const parsed = JSON.parse(fs.readFileSync(reportPath, "utf8"));
        allErrors.push(
          ...validateTestReport(parsed).map(
            (err) => `[${path.basename(reportPath)}] ${err}`
          )
        );
      } catch (err) {
        allErrors.push(
          `[${path.basename(reportPath)}] Invalid JSON: ${err.message}`
        );
      }
    }
  }

  if (allErrors.length > 0) {
    console.error("PR_EVIDENCE_GATE: FAILED");
    for (const err of allErrors) {
      console.error(`  - ${err}`);
    }
    process.exit(1);
  }

  console.log("PR_EVIDENCE_GATE: PASSED");
}

const isDirectRun =
  process.argv[1] &&
  path.resolve(process.argv[1]) === path.resolve(new URL(import.meta.url).pathname);

if (isDirectRun) {
  main();
}

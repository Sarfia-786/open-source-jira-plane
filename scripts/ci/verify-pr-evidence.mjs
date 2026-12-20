// PR content and the proposed diff are checked independently by ci/policy.py.
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

export function validateTestReport(report) {
  const fields = ["total", "passed", "failed", "skipped"];
  if (
    !report ||
    fields.some((key) => !Number.isSafeInteger(report[key]) || report[key] < 0)
  ) {
    return ["Test report must contain four non-negative integer counts."];
  }
  if (report.total < 11)
    return ["Foundation auth suite must run at least eleven tests."];
  if (
    report.total !== report.passed ||
    report.failed !== 0 ||
    report.skipped !== 0
  ) {
    return ["Every discovered Foundation test must pass."];
  }
  return [];
}

function main(argv) {
  if (argv.length !== 2 || argv[0] !== "--test-report") {
    console.error("Usage: verify-pr-evidence.mjs --test-report <file>");
    return 2;
  }
  try {
    const report = JSON.parse(readFileSync(argv[1], "utf8"));
    const errors = validateTestReport(report);
    if (errors.length) {
      console.error(errors.join("\n"));
      return 1;
    }
    console.log(
      `Verified ${report.passed} Foundation tests with no failures or skips.`,
    );
    return 0;
  } catch (error) {
    console.error(`Could not read Foundation test report: ${error.message}`);
    return 1;
  }
}

if (
  process.argv[1] &&
  pathToFileURL(process.argv[1]).href === import.meta.url
) {
  process.exitCode = main(process.argv.slice(2));
}

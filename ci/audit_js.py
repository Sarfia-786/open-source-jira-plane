"""Reject high/critical advisories and newly introduced lower-severity findings."""

import json
import subprocess
from collections import Counter
from pathlib import Path


def verify(report, baseline, returncode):
    if report.get("error") or report.get("muted"):
        raise ValueError("Incomplete or suppressed pnpm audit")
    counts = Counter()
    findings = set()
    for advisory in report["advisories"].values():
        severity = advisory["severity"]
        for item in advisory["findings"]:
            counts[severity] += 1
            findings.add(
                (
                    advisory["module_name"],
                    item["version"],
                    severity,
                    advisory["github_advisory_id"],
                )
            )
    reported = report["metadata"]["vulnerabilities"]
    if set(reported) != {
        "low",
        "info",
        "moderate",
        "high",
        "critical",
    } or counts != Counter(reported):
        raise ValueError("Inconsistent pnpm audit totals")
    if report["metadata"]["dependencies"] <= 0 or returncode != int(bool(findings)):
        raise ValueError(f"Unexpected pnpm audit result {returncode}")
    for package, version, severity, advisory in sorted(findings):
        print(
            f"{severity} {package}@{version} https://github.com/advisories/{advisory}"
        )
    if counts["critical"] or counts["high"]:
        raise ValueError("High or critical pnpm vulnerability")
    added = findings - set(map(tuple, baseline))
    if added:
        raise ValueError(f"New dependency advisories: {sorted(added)}")
    print(f"{len(findings)} previously recorded findings, no new advisories.")


if __name__ == "__main__":
    run = subprocess.run(
        ["pnpm", "audit", "--json"], stdout=subprocess.PIPE, check=False
    )
    baseline = json.loads(Path("ci/dependency-baseline.json").read_text())
    verify(json.loads(run.stdout), baseline, run.returncode)

"""Reject newly introduced high-impact CodeQL alerts and unreadable analysis output."""

import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote


def alerts(folder, changed):
    files = list(folder.rglob("*.sarif"))
    if not files:
        raise ValueError("CodeQL produced no SARIF files")
    failures = []
    for report in files:
        runs = json.loads(report.read_text())["runs"]
        if not runs:
            raise ValueError("Empty CodeQL run")
        for run in runs:
            driver = run["tool"]["driver"]
            rules = {
                r["id"]: r
                for component in [driver, *run["tool"].get("extensions", [])]
                for r in component.get("rules", [])
            }
            for result in run["results"]:
                rule = rules[result["ruleId"]]
                severity = float(
                    rule.get("properties", {}).get("security-severity") or 0
                )
                level = result.get(
                    "level", rule.get("defaultConfiguration", {}).get("level")
                )
                if severity < 7 and level != "error":
                    continue
                paths = [
                    unquote(item["physicalLocation"]["artifactLocation"]["uri"])
                    for item in result["locations"]
                ]
                if not paths:
                    raise ValueError("High severity result has no location")
                if any(
                    path in changed or any(path.endswith("/" + f) for f in changed)
                    for path in paths
                ):
                    failures.append((rule["id"], paths))
    return failures


if __name__ == "__main__":
    changed = set(
        subprocess.check_output(
            ["git", "diff", "--name-only", "-z", sys.argv[1], "HEAD"], text=True
        ).split("\0")
    ) - {""}
    failures = alerts(Path(sys.argv[2]), changed)
    if failures:
        raise SystemExit(f"Blocking CodeQL results: {failures!r}")
    print("No high-severity or error-level CodeQL alerts in changed files.")

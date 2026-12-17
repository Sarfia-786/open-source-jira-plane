"""Gate baseline and changed executable lines separately. Run from the repository root."""

import gzip
import json
import re
import subprocess
import sys
from pathlib import Path

# Combined line and branch coverage. Floors reflect measured, executable paths.
CRITICAL = {
    "plane/app/views/asset.py": 95,
    "plane/app/views/config.py": 100,
    "plane/app/views/intake/operations.py": 92,
    "plane/authentication/session.py": 90,
    "plane/utils/instance_config_variables/validation.py": 85,
    "plane/utils/storage.py": 100,
}
# Total and largest JS chunk, gzip level 6. Baselines in the quality report.
BUNDLES = {"web": (1650000, 590000), "space": (770000, 455000)}


def changed_lines(diff):
    changed = {}
    lines = None
    for line in diff.splitlines():
        if line.startswith("diff --git ") or line == "+++ /dev/null":
            lines = None
        elif line.startswith("+++ b/apiserver/"):
            path = line[len("+++ b/apiserver/") :]
            lines = changed.setdefault(path, set())
        elif match := re.match(r"^@@ -[0-9,]+ \+(\d+)(?:,(\d+))? @@", line):
            start, count = int(match[1]), int(match[2] or 1)
            if lines is None:
                if count:
                    raise ValueError("Cannot map changed Python lines to a file")
                continue
            lines.update(range(start, start + count))
    return changed


def coverage(data, changes):
    if data["totals"]["percent_covered"] < 59:
        raise ValueError("API combined coverage below 59%")
    files = data["files"]
    for path, minimum in CRITICAL.items():
        if files[path]["summary"]["percent_covered"] < minimum:
            raise ValueError(f"{path}: combined coverage below {minimum}%")
    hit = total = 0
    for path, lines in changes.items():
        if not lines or "/migrations/" in path or "/tests/" in path:
            continue
        if path not in files:
            if (
                Path("apiserver", path).is_file()
                and Path("apiserver", path).stat().st_size
            ):
                raise ValueError(f"No coverage data for {path}")
            continue
        record = files[path]
        covered = lines.intersection(record["executed_lines"])
        missed = lines.intersection(record["missing_lines"])
        if missed:
            print(f"{path}: uncovered additions {sorted(missed)}")
        hit += len(covered)
        total += len(covered) + len(missed)
    print(f"Changed executable Python lines covered: {hit}/{total}")
    if total and 100 * hit < 80 * total:
        raise ValueError("Less than 80% of changed executable Python lines covered")


def bundles():
    for app, (total, largest) in BUNDLES.items():
        folder = Path("apps", app, "dist")
        sizes = [
            len(gzip.compress(f.read_bytes(), compresslevel=6, mtime=0))
            for f in folder.glob("assets/**/*.js")
        ]
        if not sizes or not (folder / "index.html").is_file():
            raise ValueError(f"Missing production output for {app}")
        print(f"{app}: {sum(sizes)} compressed JS bytes, largest chunk {max(sizes)}")
        if sum(sizes) > total or max(sizes) > largest:
            raise ValueError(f"{app}: JS resource budget exceeded")


if __name__ == "__main__":
    if sys.argv[1:] == ["bundles"]:
        bundles()
    else:
        base = sys.argv[1]
        diff = subprocess.check_output(
            [
                "git",
                "diff",
                "--no-renames",
                "--unified=0",
                base,
                "HEAD",
                "--",
                "apiserver/plane/*.py",
            ],
            text=True,
        )
        coverage(json.loads(Path(".quality/api.json").read_text()), changed_lines(diff))

"""Run the repository's actual test entry points and validate discovery/skip counts."""

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable


def validate(output, minimum, *, tap=False):
    if tap:
        keys = ("tests", "pass", "fail", "cancelled", "skipped", "todo")
        counts = {}
        for key in keys:
            matches = re.findall(rf"^# {key} (\d+)$", output, re.MULTILINE)
            if len(matches) != 1:
                raise ValueError(f"Missing/ambiguous TAP counter: {key}")
            counts[key] = int(matches[0])
        count = counts["tests"]
        if counts["pass"] != count or any(counts[key] for key in keys[2:]):
            raise ValueError(f"Unexpected TAP results: {counts}")
    else:
        matches = re.findall(r"^Ran (\d+) tests? in .+$", output, re.MULTILINE)
        if len(matches) != 1 or not re.search(r"^OK$", output, re.MULTILINE):
            raise ValueError("Test runner did not report an unqualified OK")
        if re.search(r"^OK \(|^FAILED|^.* \.\.\. skipped ", output, re.MULTILINE):
            raise ValueError("Skipped, expected failure or incomplete test")
        count = int(matches[0])
    if count < minimum:
        raise ValueError(f"Only {count} tests ran, expected at least {minimum}")
    return count


def execute(command, minimum, cwd=ROOT, *, tap=False):
    run = subprocess.run(
        command,
        check=False,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    print(run.stdout, flush=True)
    run.check_returncode()
    count = validate(run.stdout, minimum, tap=tap)
    print(f"Verified {count} passing tests with no skips", flush=True)


def node():
    execute(
        [
            "node",
            "--test",
            "--test-reporter=tap",
            "--experimental-test-coverage",
            "--test-coverage-include=packages/navigation/routes.ts",
            "--test-coverage-lines=100",
            "--test-coverage-branches=100",
            "--test-coverage-functions=100",
            "packages/navigation/routes.test.mjs",
        ],
        7,
        tap=True,
    )
    os.environ["NODE_PATH"] = str(ROOT / "apps/web")
    specs = sorted(str(p) for p in ROOT.glob("apps/web/tests/*.test.cjs"))
    if not specs:
        raise ValueError("Missing Web unit tests")
    execute(["node", "--test", "--test-reporter=tap", *specs], 21, tap=True)


def main(suite):
    if sys.flags.optimize:
        raise ValueError("Tests require Python assertions enabled")
    if suite == "node":
        return node()
    if suite in ("django", "minio"):
        args = [PYTHON, "manage.py", "test"]
        if suite == "django":
            if not os.environ.get("PLANE_TEST_WEB_URL"):
                raise ValueError(
                    "Built Web and Space must be running for Django live browser tests"
                )
            args[1:1] = ["-m", "coverage", "run", "--rcfile=../ci/coverage.ini"]
        label = "plane.tests" if suite == "django" else "plane.tests.minio"
        return execute(
            [*args, label, "--noinput", "-v2"],
            152 if suite == "django" else 3,
            ROOT / "apiserver",
        )
    suites = {
        "web": ("apps/web/tests", 18),
        "intake": ("tests/browser", 5),
        "deploy": ("deployments/tests", 13),
        "proxy": ("apps/proxy/tests", 6),
        "storage": ("apps/storage/tests", 3),
        "policy": ("ci/tests", 10),
    }
    location, minimum = suites[suite]
    execute(
        [PYTHON, "-m", "unittest", "discover", "-s", location, "-p", "test*.py", "-v"],
        minimum,
    )


if __name__ == "__main__":
    main(sys.argv[1])

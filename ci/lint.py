"""Review the proposed changes without imposing a mass reformat of legacy code."""

import subprocess
import sys
from pathlib import Path

from policy import inspect, local_files


def run(*cmd):
    subprocess.run(cmd, check=True)


def main(base):
    run("git", "diff", "--check", base, "HEAD")
    names = subprocess.check_output(
        ["git", "diff", "--diff-filter=ACMR", "--name-only", "-z", base, "HEAD"],
        text=True,
    )
    paths = [Path(p) for p in names.split("\0") if p]
    if any(p.is_symlink() for p in paths):
        raise ValueError("Unexpected symlink in the proposed change")
    errors = inspect(local_files(base), reviewed=True)
    if errors:
        raise ValueError(errors)
    py = [str(p) for p in paths if p.suffix == ".py" and "migrations" not in p.parts]
    js = [
        str(p)
        for p in paths
        if p.suffix in {".ts", ".js", ".tsx", ".jsx", ".mjs", ".cjs"}
    ]
    if py:
        run("ruff", "format", "--check", "--", *py)
        run(
            "ruff",
            "check",
            "--select",
            "E4,E7,E9,F,I,B,S102,S307,S506,S602,S605,S608",
            "--",
            *py,
        )
    if js:
        run("pnpm", "exec", "prettier", "--check", "--", *js)
        run("pnpm", "exec", "eslint", "--max-warnings", "0", "--no-ignore", "--", *js)
    for path in paths:
        if path.suffix == ".sh":
            run("bash", "-n", "--", str(path))


if __name__ == "__main__":
    main(sys.argv[1])

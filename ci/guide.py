"""Keep human and agent instructions byte-for-byte in sync with the standing issue."""

import sys
from pathlib import Path

MARKER = "<!-- BEGIN mandatory verification -->"
END = "<!-- END mandatory verification -->"


def sync(check):
    guide = Path("docs/engineering/verification.md").read_text().strip()
    for dependency in (
        "docs/engineering/incidents.md",
        "docs/engineering/controls.md",
        ".github/pull_request_template.md",
    ):
        if not Path(dependency).read_text().strip():
            raise ValueError(f"Empty guide dependency: {dependency}")
    for filename in ("AGENTS.md", "CONTRIBUTING.md"):
        file = Path(filename)
        source = file.read_text()
        if source.count(MARKER) != 1 or source.count(END) != 1:
            raise ValueError(f"{file}: expected one verification section")
        start, rest = source.split(MARKER)
        _, last = rest.split(END)
        expected = start + MARKER + "\n\n" + guide + "\n\n" + END + last
        if check and source != expected:
            raise ValueError(f"{file}: run python ci/guide.py --write")
        if not check:
            file.write_text(expected)


if __name__ == "__main__":
    if sys.argv[1:] not in (["--check"], ["--write"]):
        raise SystemExit("Choose --check or --write")
    sync(sys.argv[1] == "--check")

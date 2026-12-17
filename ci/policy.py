"""Read PR metadata and patches as data. Never import, check out or run candidate code here."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

TEMPLATE = Path(".github/pull_request_template.md")
CONTROL = re.compile(
    r"^(?:\.github/|ci/|packages/(?:eslint-config-custom|tsconfig)/|AGENTS\.md$|CONTRIBUTING\.md$|docs/engineering/verification\.md$|"
    r"(?:.*/)?(?:CODEOWNERS|\.coveragerc|\.gitattributes|\.npmrc|\.prettier.*|\.eslint.*|"
    r"package\.json|ruff\.toml|pyproject\.toml|tsconfig.*\.json|turbo\.json|pnpm-workspace\.yaml)$)"
)
TEST = re.compile(
    r"(^|/)(tests?/|test_[^/]+\.py$|[^/]+_test\.go$|[^/]+\.(?:spec|test)\.[cm]?[jt]sx?$)"
)
SOURCE = re.compile(r"\.(?:py|go|[cm]?[jt]sx?)$")
DISABLE = re.compile(
    r"(?:@(?:unittest\.)?(?:skip|expectedFailure)|\b(?:skipTest|SkipNow|Skipf?|xfail)\s*\(|"
    r"\b(?:test|it|describe|suite)\.(?:skip|only|todo)\b|pytest\.mark\.(?:skip|xfail)|"
    r"\b(?:eslint-disable|noqa|nosec|pragma:\s*no cover|istanbul ignore|c8 ignore|"
    r"@ts-(?:ignore|nocheck)|type:\s*ignore|nosemgrep)\b|\bcontinue-on-error:\s*true|"
    r"\|\|\s*true\s*$|^\s*(?:assert\s+True\b|(?:self\.)?assertTrue\(True\)))"
)
STUB = re.compile(
    r"(?:\b(?:TODO|FIXME)\s*[:(]|\bNotImplementedError\b|"
    r"(?:throw new Error|panic)\(\s*[\"'](?:not implemented|todo)|"
    r"^\s*(?:return\s+)?(?:mock|dummy|fake)(?:Data|Response)\b)",
    re.IGNORECASE,
)
ASSERTION = re.compile(
    r"(?:\b(?:assert\w*|expect|require|test|it|describe|Test\w+|test_\w+)\b|\.Errorf?\(|\.Fatalf?\()"
)
MISSING = re.compile(
    r"(?i)\b(?:TODO|TBD|FIXME|pending|not run|not tested|placeholder)\b"
)


def evidence(body, template):
    errors = []
    body = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL).replace("\r", "")
    fields = re.split(r"(?m)^## (.+)\n", body)
    headings = fields[1::2]
    sections = dict(zip(headings, fields[2::2], strict=True))
    if headings != re.findall(r"(?m)^## (.+)$", template):
        return ["Use all PR template headings, once, in order."]
    ids = re.findall(
        r"(?im)^(?:refs|closes|fixes|resolves) #([1-9]\d*)\b", sections["Issue"]
    )
    if not ids:
        errors.append("Link a specific issue with Refs #N or Closes #N.")
    if re.search(
        r"(?i)\b(?:close[sd]?|fix(?:es|ed)?|resolve[sd]?)\s+#(?:1|87|91|92)\b", body
    ):
        errors.append("Keep standing trackers and guide open.")
    for name in ("Acceptance evidence", "Verification log", "Risks and exclusions"):
        value = sections[name].strip()
        if len(value) < 32 or value in template or MISSING.search(value):
            errors.append(f"Supply actual evidence under {name}.")
    evidence_log = sections["Verification log"]
    if not re.search(r"`[^`\n]{5,}`", evidence_log) or not re.search(
        r"(?i)\b\d+\s*(?:/\s*\d+|passed|tests?|checks?|ms|s\b)", evidence_log
    ):
        errors.append("Include backticked commands and numerical results.")
    if not re.search(
        r"(?i)\b(?:fail(?:ed|s|ure)?|rejected|before|reproduced)\b", evidence_log
    ):
        errors.append("Include the negative or pre-fix result.")
    required = re.findall(r"(?m)^- \[ \] (.+)$", template)
    completed = re.findall(r"(?im)^- \[x\] (.+)$", sections["Required checklist"])
    if not required or completed != required or "- [ ]" in body:
        errors.append("Complete the unchanged required checklist.")
    return errors


def inspect(files, reviewed=False):
    errors = []
    feature = False
    test_added = False
    for file in files:
        path = file["filename"]
        old = file.get("previous_filename", path)
        patch = file.get("patch")
        test = bool(TEST.search(path))
        original_test = bool(TEST.search(old))
        if CONTROL.match(path) or CONTROL.match(old):
            if not reviewed:
                errors.append(
                    f"{path}: verification control needs independent maintainer approval on this SHA"
                )
            if not path.startswith(".github/workflows/"):
                continue
        relevant = (
            SOURCE.search(path)
            or test
            or original_test
            or path.startswith(".github/workflows/")
            or path.endswith(".sh")
        )
        if not relevant:
            continue
        if original_test and (file["status"] == "removed" or not test):
            errors.append(f"{path}: test removal is prohibited")
        if not patch:
            errors.append(f"{path}: missing patch for verification")
            continue
        additions = [
            x[1:]
            for x in patch.splitlines()
            if x.startswith("+") and not x.startswith("+++ ")
        ]
        removed = [
            x[1:]
            for x in patch.splitlines()
            if x.startswith("-") and not x.startswith("--- ")
        ]
        if "additions" in file and (
            len(additions) != file["additions"] or len(removed) != file["deletions"]
        ):
            errors.append(f"{path}: incomplete patch, split the change")
        if original_test:
            normalized = {"".join(line.split()) for line in additions}
            lost = [
                x for x in removed if x.strip() and "".join(x.split()) not in normalized
            ]
            if any(ASSERTION.search(x) for x in lost) and not any(
                ASSERTION.search(x) for x in additions
            ):
                errors.append(
                    f"{path}: removed tests or assertions without a replacement"
                )
            if lost and not reviewed:
                errors.append(
                    f"{path}: changing existing tests needs independent review"
                )
        if test:
            test_added |= any(ASSERTION.search(x) for x in additions)
        elif SOURCE.search(path) and "/migrations/" not in path:
            feature = True
        for line in additions:
            if DISABLE.search(line) or (not test and STUB.search(line)):
                errors.append(
                    f"{path}: new suppression, disabled test or implementation stub"
                )
                break
    if feature and not test_added:
        errors.append(
            "Production code changed without an executable test or assertion."
        )
    return errors


def local_files(base):
    def git(*args):
        return subprocess.check_output(
            ["git", "diff", "--no-renames", *args], text=True
        )

    for name in git("--name-only", "-z", base, "HEAD").split("\0"):
        if name:
            patch = git("--no-ext-diff", "--no-textconv", base, "HEAD", "--", name)
            yield {
                "filename": name,
                "patch": patch,
                "status": "removed" if "\ndeleted file mode" in patch else "modified",
            }


def resolve_request(event, api):
    # workflow_run comes from GitHub. No candidate-controlled artifact or
    # branch name is interpreted as an API path or as an executable ref.
    run = event["workflow_run"]
    repo_id = event["repository"]["id"]
    head = run["head_sha"]
    if (
        run["event"] not in ("pull_request", "pull_request_review")
        or run["path"] != ".github/workflows/request-policy.yml"
        or run["repository"]["id"] != repo_id
        or run["conclusion"] != "success"
        or not re.fullmatch(r"[0-9a-f]{40}", head)
    ):
        raise ValueError("Invalid or failed policy request")
    # Fork workflow runs may omit pull_requests. Resolve the association
    # from GitHub and reject ambiguous or stale matches.
    candidates = run.get("pull_requests") or api(
        f"commits/{head}/pulls?per_page=100", True
    )
    matches = [
        int(pr["number"])
        for pr in candidates
        if pr.get("state", "open") == "open"
        and pr["head"]["sha"] == head
        and pr["base"]["ref"] == "main"
        and pr["base"]["repo"]["id"] == repo_id
    ]
    if len(matches) != 1:
        raise ValueError("Expected one open PR for this commit into main")
    return matches[0], head


def github():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    prefix = f"repos/{os.environ['GITHUB_REPOSITORY']}"

    def api(path, pages=False):
        command = ["gh", "api", f"{prefix}/{path}"]
        if pages:
            command.extend(["--paginate", "--slurp"])
        result = json.loads(subprocess.check_output(command))
        return [item for page in result for item in page] if pages else result

    number, head = resolve_request(event, api)
    ref = f"pulls/{number}"
    pr = api(ref)
    if (
        pr["state"] != "open"
        or pr["head"]["sha"] != head
        or pr["base"]["ref"] != "main"
    ):
        raise ValueError("Stale head or wrong target")
    files = api(f"{ref}/files?per_page=100", True)
    if len(files) != pr["changed_files"] or len(files) >= 3000:
        raise ValueError("Cannot verify complete PR diff")
    # A code author cannot authorize their own changes to CI or existing assertions.
    decisions = {}
    for review in api(f"{ref}/reviews?per_page=100", True):
        if review["state"] in {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}:
            decisions[review["user"]["login"]] = review
    reviewed = any(
        user != pr["user"]["login"]
        and r["state"] == "APPROVED"
        and r["commit_id"] == head
        and (
            user == pr["base"]["repo"]["owner"]["login"]
            or api(f"collaborators/{user}/permission")["permission"]
            in {"admin", "maintain", "write"}
        )
        for user, r in decisions.items()
    )
    body = pr.get("body") or ""
    errors = evidence(body, TEMPLATE.read_text()) + inspect(files, reviewed)
    for issue in set(
        re.findall(r"(?im)^(?:refs|closes|fixes|resolves) #([1-9]\d*)\b", body)
    ):
        linked = api(f"issues/{issue}")
        if linked.get("pull_request") or linked["state"] != "open":
            errors.append("Reference an open issue, not another PR or a closed ticket.")
    current = api(ref)
    if (
        current["state"] != "open"
        or current["base"]["ref"] != "main"
        or pr["head"]["sha"] != current["head"]["sha"]
        or body != (current.get("body") or "")
    ):
        errors.append("PR changed during review")
    return errors


if __name__ == "__main__":
    if sys.argv[1:] == ["--github"]:
        problems = github()
    else:
        base, path = sys.argv[1:]
        problems = evidence(Path(path).read_text(), TEMPLATE.read_text()) + inspect(
            local_files(base), reviewed=True
        )
    for problem in problems:
        print("Policy violation:", repr(problem))
    if problems:
        raise SystemExit(1)
    print("Verification policy passed.")

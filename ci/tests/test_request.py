"""Exercise the trusted workflow's GitHub API boundary and fail-closed decisions."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from ci import policy

SHA = "a" * 40
BASE = {"ref": "main", "repo": {"id": 31, "owner": {"login": "maintainer"}}}
LINK = {"number": 8, "head": {"sha": SHA}, "base": BASE}
RUN = {
    "event": "pull_request",
    "path": ".github/workflows/request-policy.yml",
    "head_sha": SHA,
    "conclusion": "success",
    "repository": {"id": 31},
    "pull_requests": [LINK],
}


def event(**fields):
    return {"repository": {"id": 31}, "workflow_run": {**RUN, **fields}}


class RequestTests(unittest.TestCase):
    def test_pressing_edit_or_review_resolves_the_same_revision(self):
        api = Mock()
        for trigger in ("pull_request", "pull_request_review"):
            self.assertEqual(
                policy.resolve_request(event(event=trigger), api), (8, SHA)
            )
        api.assert_not_called()

    def test_forks_need_a_unique_verified_link(self):
        api = Mock(return_value=[dict(LINK, state="closed"), LINK])
        empty = event(pull_requests=[])
        self.assertEqual(policy.resolve_request(empty, api), (8, SHA))
        api.assert_called_once_with(f"commits/{SHA}/pulls?per_page=100", True)
        for candidates in (
            [],
            [LINK, dict(LINK, number=12)],
            [dict(LINK, head={"sha": "b" * 40})],
            [dict(LINK, base=dict(BASE, ref="other"))],
            [dict(LINK, base=dict(BASE, repo={"id": 200}))],
        ):
            api.return_value = candidates
            with self.assertRaisesRegex(ValueError, "Expected one open"):
                policy.resolve_request(empty, api)

    def test_unrelated_or_failed_run_cannot_approve(self):
        api = Mock()
        for change in (
            {"event": "push"},
            {"path": "other.yml"},
            {"repository": {"id": 999}},
            {"conclusion": "failure"},
            {"conclusion": "skipped"},
            {"head_sha": "bad/ref"},
        ):
            with self.assertRaisesRegex(ValueError, "Invalid or failed"):
                policy.resolve_request(event(**change), api)
        api.assert_not_called()

    def test_actual_policy_rechecks_evidence_authority_and_latest_head(self):
        template = policy.TEMPLATE.read_text()
        body = """## Issue
Refs #92

## Acceptance evidence
A changed budget must require approval from an independent maintainer.

## Verification log
The command `python ci/suites.py policy` ran 17 tests. A stale approval failed.

## Risks and exclusions
Test-only change with no published runtime behavior. Revert the control commit.

## Required checklist""" + template.split("## Required checklist")[1].replace(
            "[ ]", "[x]"
        )
        pr = {
            **LINK,
            "state": "open",
            "user": {"login": "author"},
            "body": body,
            "changed_files": 1,
        }
        review = {
            "user": {"login": "maintainer"},
            "state": "APPROVED",
            "commit_id": SHA,
        }
        files = [
            {
                "filename": "ci/budgets.py",
                "status": "modified",
                "patch": "-limit = 3\n+limit = 2",
            }
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "event.json"
            path.write_text(json.dumps(event()))
            with patch.dict(
                os.environ, GITHUB_EVENT_PATH=str(path), GITHUB_REPOSITORY="org/repo"
            ):

                def check(reviews, current=pr, issue_state="open", original=pr):
                    data = [
                        original,
                        [files],
                        [reviews],
                        {"state": issue_state},
                        current,
                    ]
                    with patch.object(
                        policy.subprocess,
                        "check_output",
                        side_effect=list(map(json.dumps, data)),
                    ) as api:
                        errors = policy.github()
                    self.assertEqual(
                        api.call_args_list[1].args[0],
                        [
                            "gh",
                            "api",
                            "repos/org/repo/pulls/8/files?per_page=100",
                            "--paginate",
                            "--slurp",
                        ],
                    )
                    return " ".join(errors)

                self.assertEqual(check([review]), "")
                for rejected in (
                    [],
                    [dict(review, commit_id="c" * 40)],
                    [dict(review, user={"login": "author"})],
                    [review, dict(review, state="DISMISSED")],
                ):
                    self.assertIn("independent maintainer", check(rejected))
                self.assertIn("closed ticket", check([review], issue_state="closed"))
                self.assertIn(
                    "changed during review",
                    check([review], current=dict(pr, head={"sha": "d" * 40})),
                )
                self.assertIn(
                    "changed during review",
                    check([review], current=dict(pr, body="edited")),
                )
                self.assertIn(
                    "checklist",
                    check(
                        [review], original=dict(pr, body=body.replace("[x]", "[ ]", 1))
                    ),
                )

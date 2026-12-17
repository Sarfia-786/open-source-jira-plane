import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ci import audit_js, budgets, gate, policy, security, suites


def change(path, patch, status="modified"):
    return {"filename": path, "patch": patch, "status": status}


class Controls(unittest.TestCase):
    def test_status_is_fail_closed(self):
        jobs = {job: {"result": "success"} for job in gate.REQUIRED}
        gate.gate(jobs)
        for value in ["failure", "skipped", "cancelled", None]:
            with self.assertRaises(ValueError):
                gate.gate({**jobs, "api": {"result": value}})
        del jobs["recovery"]
        with self.assertRaises(ValueError):
            gate.gate(jobs)

    def test_no_tests_missing_summary_or_unexpected_skip(self):
        result = "Ran 2 tests in 0.1s\n\nOK\n"
        self.assertEqual(suites.validate(result, 2), 2)
        for report in [
            result.replace("2 tests", "0 tests"),
            result.replace("OK", "OK (skipped=1)"),
            result.replace("OK", "OK (expected failures=1)"),
            "OK",
            result + result,
        ]:
            with self.assertRaises(ValueError):
                suites.validate(report, 2)

    def test_javascript_results(self):
        text = "# tests 3\n# pass 3\n# fail 0\n# cancelled 0\n# skipped 0\n# todo 0\n"
        self.assertEqual(suites.validate(text, 3, tap=True), 3)
        for bad in ("cancelled", "todo", "skipped", "fail"):
            with self.assertRaises(ValueError):
                suites.validate(text.replace(bad + " 0", bad + " 1"), 3, tap=True)

    def test_policy_rejects_disabled_checks_and_placeholders(self):
        for body in [
            "+test.skip('x', check)",
            "+@unittest.skip('broken')",
            "+assert True",
            "+it.only('single', fn)",
        ]:
            self.assertTrue(policy.inspect([change("apps/tests/test_roles.py", body)]))
        for body in [
            "+raise NotImplementedError",
            "+return mockResponse",
            "+// TODO: implement login",
            "+# noqa: S102",
        ]:
            self.assertTrue(
                policy.inspect(
                    [
                        change("app.py", body),
                        change("tests/test_login.py", "+assert user.pk"),
                    ]
                )
            )

    def test_existing_assertions_require_independent_review(self):
        change_set = [
            change(
                "tests/test_policy.py",
                "-self.assertEqual(response.status_code,403)\n+self.assertTrue(response)",
            )
        ]
        self.assertTrue(policy.inspect(change_set))
        self.assertTrue(
            policy.inspect(
                [change("tests/test_login.py", "-assert valid", "removed")], True
            )
        )
        self.assertTrue(
            policy.inspect(
                [change("tests/test_login.py", "-assert valid\n+pass")], True
            )
        )

    def test_verification_controls_and_partial_diffs(self):
        for filename in (
            ".github/workflows/core.yml",
            "ci/budgets.py",
            ".github/CODEOWNERS",
            "ci/coverage.ini",
        ):
            self.assertTrue(policy.inspect([change(filename, "-min=95\n+min=0")]))
        partial = dict(
            change("apps/web/tests/x.test.cjs", "+assert.ok(x)"),
            additions=20,
            deletions=0,
        )
        self.assertTrue(policy.inspect([partial]))

    def test_no_production_change_without_a_test(self):
        files = [change("apps/item.ts", "+return item.owner;")]
        self.assertTrue(policy.inspect(files))
        files.append(
            change("apps/web/tests/items.test.cjs", "+assert.equal(item.owner, user);")
        )
        self.assertFalse(policy.inspect(files))

    def test_evidence_cannot_be_an_unedited_template(self):
        template = policy.TEMPLATE.read_text()
        self.assertTrue(policy.evidence(template, template))
        completed = template.replace("[ ]", "[x]").replace("#NN", "#12")
        self.assertTrue(policy.evidence(completed, template))
        body = (
            completed.replace(
                next(s for s in completed.splitlines() if "Criterion →" in s),
                "A non-member is denied a signed URL in test_project_access.",
            )
            .replace(
                next(s for s in completed.splitlines() if "Command →" in s),
                "`python ci/suites.py web` 18 passed, 1 failed before the fix.",
            )
            .replace(
                next(s for s in completed.splitlines() if "Regression →" in s),
                "Negative control rejected the pre-fix response.",
            )
            .replace(
                next(s for s in completed.splitlines() if "Applicable risks" in s),
                "Storage policy changed. No UI routes changed. Restore the prior policy on rollback.",
            )
        )
        self.assertFalse(policy.evidence(body, template))
        self.assertTrue(
            policy.evidence(body.replace("Refs #12", "Closes #1"), template)
        )
        self.assertTrue(policy.evidence(body.replace("[x]", "[ ]", 1), template))

    def test_changed_line_coverage_and_baseline(self):
        path = "plane/session.py"
        mapping = budgets.changed_lines(
            "+++ b/apiserver/plane/session.py\n@@ -2 +2,5 @@\n@@ -10 +12,0 @@"
        )
        self.assertEqual(mapping[path], set(range(2, 7)))
        record = {"executed_lines": [2, 3, 4, 5], "missing_lines": [6]}
        metrics = {"files": {path: record}, "totals": {"percent_covered": 70}}
        with patch.object(budgets, "CRITICAL", {}):
            budgets.coverage(metrics, mapping)
            record["executed_lines"].pop()
            record["missing_lines"].append(5)
            with self.assertRaises(ValueError):
                budgets.coverage(metrics, mapping)
            metrics["totals"]["percent_covered"] = 58
            with self.assertRaises(ValueError):
                budgets.coverage(metrics, {})

    def test_coverage_file_deletions_and_unmapped_hunks(self):
        removed = "+++ /dev/null\n@@ -1,10 +0,0 @@"
        self.assertEqual(budgets.changed_lines(removed), {})
        with self.assertRaisesRegex(ValueError, "Cannot map"):
            budgets.changed_lines(removed + "\n@@ -4,1 +5,1 @@")

    def test_protected_module_and_payload_budgets(self):
        with patch.object(budgets, "CRITICAL", {"a.py": 95}):
            metrics = {
                "totals": {"percent_covered": 99},
                "files": {"a.py": {"summary": {"percent_covered": 94}}},
            }
            with self.assertRaisesRegex(ValueError, "a.py"):
                budgets.coverage(metrics, {})
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with patch.object(budgets, "BUNDLES", {tmp: (1024, 5)}):
                with self.assertRaisesRegex(ValueError, "Missing production"):
                    budgets.bundles()
                assets = folder / "dist" / "assets"
                assets.mkdir(parents=True)
                (folder / "dist" / "index.html").write_text("<html></html>")
                (assets / "app.js").write_text("console.log(1)")
                with self.assertRaisesRegex(ValueError, "budget exceeded"):
                    budgets.bundles()

    def test_dependency_audit_rejects_new_or_muted_findings_and_tool_failures(self):
        item = {
            "severity": "low",
            "module_name": "tool",
            "github_advisory_id": "GHSA-example",
            "findings": [{"version": "1.2"}],
        }
        totals = dict.fromkeys(["low", "moderate", "info", "high", "critical"], 0)
        report = {
            "metadata": {"vulnerabilities": totals, "dependencies": 7},
            "advisories": {},
        }
        audit_js.verify(report, [], 0)
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            audit_js.verify(report, [], 1)
        totals["low"] = 1
        report["advisories"] = {"1": item}
        baseline = [("tool", "1.2", "low", "GHSA-example")]
        audit_js.verify(report, baseline, 1)
        with self.assertRaisesRegex(ValueError, "New dependency"):
            audit_js.verify(report, [], 1)
        with self.assertRaisesRegex(ValueError, "suppressed"):
            audit_js.verify(dict(report, muted=["ignored"]), baseline, 1)
        totals.update(low=0, high=1)
        item["severity"] = "high"
        with self.assertRaisesRegex(ValueError, "High or critical"):
            audit_js.verify(report, [("tool", "1.2", "high", "GHSA-example")], 1)

    def test_codeql_reports_are_required_and_block_on_risky_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with self.assertRaises(ValueError):
                security.alerts(folder, {"app.py"})
            run = {
                "tool": {
                    "driver": {
                        "rules": [
                            {"id": "sql", "properties": {"security-severity": "8.8"}}
                        ]
                    }
                },
                "results": [
                    {
                        "ruleId": "sql",
                        "locations": [
                            {
                                "physicalLocation": {
                                    "artifactLocation": {"uri": "app.py"}
                                }
                            }
                        ],
                    }
                ],
            }
            (folder / "sample.sarif").write_text(json.dumps({"runs": [run]}))
            self.assertEqual(security.alerts(folder, {"app.py"}), [("sql", ["app.py"])])
            self.assertFalse(security.alerts(folder, {"other.py"}))

"""Chromium smoke tests for the Intake workflow using local API fixtures.

Start the built Web app. In another shell, install
Playwright for Python 3.11+, run playwright install chromium and then run
python tests/browser/test_intake.py. Set PLANE_TEST_URL for custom ports.
"""

import os
import unittest
from datetime import UTC, datetime
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

BASE = os.getenv("PLANE_TEST_URL", "http://localhost:3000").rstrip("/")
PROJECT = "/acme/projects/alpha/"
API = "/api/workspaces/acme/projects/alpha/"


class IntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()

    def setUp(self):
        self.page = self.browser.new_page(has_touch=True, viewport={"width": 1366, "height": 820})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5000)
        self.page.route("**/*", self.respond)
        self.errors = []
        self.updates = []
        self.role = 15
        self.workspace_role = 20
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.entry = {
            "id": "entry",
            "status": -2,
            "snoozed_till": None,
            "duplicate_to": None,
            "source": "in-app",
        }
        self.issue = {
            "id": "task",
            "name": "Fix printer",
            "project_id": "alpha",
            "project": "alpha",
            "sequence_id": 1,
            "workspace": "workspace",
            "workspace__slug": "acme",
            "project__identifier": "A",
            "state_id": "triage-state",
            "issue_inbox": [self.entry],
            "priority": "high",
            "assignee_ids": [],
            "module_ids": [],
            "label_ids": [],
            "start_date": None,
            "target_date": None,
            "estimate_point": None,
            "description_html": "<p>Investigate printer</p>",
            "created_by": "alice",
            "updated_by": "alice",
            "created_at": "2026-01-06T00:00:00Z",
            "updated_at": "2026-01-06T00:00:00Z",
        }

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def respond(self, route):
        url = urlsplit(route.request.url)
        if url.netloc != urlsplit(BASE).netloc:
            return route.abort()
        path = url.path
        if not path.startswith("/api/"):
            return route.continue_()
        request_list = API + "inboxes/triage/inbox-issues/"
        if path == request_list + "task/" and route.request.method == "PATCH":
            data = route.request.post_data_json
            self.updates.append(data)
            self.entry.update(data)
            if data["status"] == 1:
                self.issue["state_id"] = "open"
                self.entry["snoozed_till"] = None
        user = {
            "id": "alice",
            "email": "alice@example.org",
            "first_name": "Alice",
            "display_name": "Alice",
            "is_onboarded": True,
            "is_tour_completed": True,
            "is_email_verified": True,
            "theme": {"theme": "light"},
            "user_timezone": "UTC",
            "onboarding_step": {
                "profile_complete": True,
                "workspace_create": True,
                "workspace_join": True,
                "invite_team": True,
            },
        }
        workspace = {"id": "workspace", "slug": "acme", "name": "Acme", "role": self.workspace_role, "owner": user}
        alpha = {
            "id": "alpha",
            "name": "Alpha project",
            "identifier": "A",
            "workspace": "workspace",
            "is_member": True,
            "member_role": self.role,
            "network": 2,
            "cycle_view": True,
            "module_view": True,
            "issue_views_view": True,
            "page_view": True,
            "inbox_view": True,
            "sort_order": 1,
            "created_at": "2026-01-06T00:00:00Z",
        }
        inbox = {"id": "triage", "project": "alpha", "name": "Inbox", "pending_issue_count": 1}
        fixtures = {
            request_list: [self.issue],
            API + "issues/": [
                {
                    "id": "original",
                    "project_id": "alpha",
                    "state_id": "open",
                    "sequence_id": 2,
                    "name": "Existing ticket",
                }
            ],
            request_list + "task/": self.issue,
            API + "states/": [
                {
                    "id": "open",
                    "name": "Open",
                    "group": "started",
                    "project_id": "alpha",
                    "project": "alpha",
                    "color": "#0088ff",
                    "sequence": 1,
                }
            ],
            API + "members/": [{"id": "member", "member": "alice", "role": self.role, "project": "alpha"}],
            "/api/workspaces/acme/members/": [
                {"id": "member", "member": user, "role": self.workspace_role, "workspace": "workspace"}
            ],
            "/api/instances/": {"is_setup_done": True, "is_signup_screen_visited": True},
            "/api/instances/admins/": [{"user_detail": user}],
            "/api/configs/": {"email_password_login": True},
            "/api/auth/csrf/": {"csrf_token": "session-test", "user": {"id": user["id"]}},
            "/api/users/me/": user,
            "/api/users/me/instance-admin/": {"is_instance_admin": True},
            "/api/users/me/workspaces/": [workspace],
            "/api/users/me/settings/": {"workspace": {"last_workspace_slug": "acme"}},
            "/api/users/me/workspaces/acme/project-roles/": {"alpha": self.role},
            "/api/workspaces/acme/": workspace,
            "/api/workspaces/acme/workspace-members/me/": {"role": self.workspace_role, "member": user},
            "/api/workspaces/acme/projects/": [alpha],
            "/api/workspaces/acme/projects/alpha/": alpha,
            "/api/workspaces/acme/projects/alpha/inboxes/": [inbox],
            "/api/workspaces/acme/projects/alpha/inboxes/triage/": inbox,
        }
        if path.endswith("project-members/me/"):
            data = {"role": self.role, "member": user}
        elif path.endswith("user-properties/"):
            data = {"filters": {}, "display_filters": {"layout": "list"}, "display_properties": {}}
        elif path.rstrip("/").endswith("/users/notifications"):
            data = {"results": [], "total_count": 0}
        else:
            data = fixtures.get(path, [])
        route.fulfill(json=data)

    def visit(self):
        self.page.goto(BASE + PROJECT + "inbox/triage?inboxIssueId=task", wait_until="networkidle")
        expect(self.page.get_by_text("Pending", exact=True)).to_be_visible()
        self.check_triage()

    def check_triage(self):
        expect(self.page.get_by_text("Triage", exact=True)).to_be_visible()

    def button(self, name):
        return self.page.get_by_role("button", name=name, exact=True)

    def test_snooze_then_accept(self):
        self.visit()
        self.button("Snooze").click()
        self.button("Snooze").last.click()
        expect(self.page.get_by_text("Snoozed", exact=True)).to_be_visible()
        self.check_triage()
        self.assertEqual(self.updates[0]["status"], 0)
        deadline = datetime.fromisoformat(self.updates[0]["snoozed_till"])
        self.assertGreater(deadline, datetime.now(UTC))

        self.button("Accept").click()
        self.button("Accept Issue").click()
        expect(self.page.get_by_text("Accepted", exact=True)).to_be_visible()
        expect(self.page.get_by_text("Triage", exact=True)).to_have_count(0)
        expect(self.page.get_by_text("Open", exact=True).first).to_be_visible()
        expect(self.button("Decline")).to_have_count(0)
        self.assertEqual(self.updates[1], {"status": 1})

    def test_decline(self):
        self.visit()
        self.button("Decline").click()
        self.button("Decline Issue").click()
        expect(self.page.get_by_text("Declined", exact=True)).to_be_visible()
        self.check_triage()
        expect(self.button("Accept")).to_have_count(0)
        self.assertEqual(self.updates, [{"status": -1}])

    def test_mark_duplicate(self):
        self.visit()
        self.button("Mark as duplicate").click()
        self.page.get_by_text("Existing ticket", exact=True).click()
        self.button("Mark as original").click()
        expect(self.page.get_by_text("Duplicate", exact=True).first).to_be_visible()
        self.check_triage()
        self.assertEqual(self.updates, [{"status": 2, "duplicate_to": "original"}])

    def test_viewer_cannot_triage(self):
        self.role = 10
        self.check_read_only()

    def test_workspace_viewer_with_project_write_role_cannot_triage(self):
        self.workspace_role = 10
        self.check_read_only()

    def check_read_only(self):
        self.visit()
        for name in ("Accept", "Decline", "Mark as duplicate", "Snooze"):
            expect(self.button(name)).to_have_count(0)
        self.assertEqual(self.updates, [])


if __name__ == "__main__":
    unittest.main()

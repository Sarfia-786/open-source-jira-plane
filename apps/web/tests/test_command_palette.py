"""Chromium smoke tests for Power K using local API fixtures.

Start a built Web app with pnpm --filter web start. In another shell, install
Playwright for Python, run playwright install chromium and then run
python apps/web/tests/test_command_palette.py. Set PLANE_TEST_URL for custom ports.
"""

import os
import unittest
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

BASE = os.getenv("PLANE_TEST_URL", "http://localhost:3000").rstrip("/")
PROJECT = "/acme/projects/alpha/"
API = "/api/workspaces/acme/projects/alpha/"


class PaletteTests(unittest.TestCase):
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
        self.deletions = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.search = self.page.locator("[cmdk-input]")
        self.selected = self.page.locator('[cmdk-item][aria-selected="true"]')
        self.issue = {
            "id": "task",
            "name": "Fix printer",
            "project_id": "alpha",
            "project": "alpha",
            "sequence_id": 1,
            "workspace": "workspace",
            "workspace__slug": "acme",
            "project__identifier": "A",
            "state_id": "open",
            "state": "open",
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
        self.doc = {
            "id": "doc",
            "name": "Project plan",
            "description_html": "<p>Introduction</p>",
            "owned_by": "alice",
            "created_by": "alice",
            "updated_by": "alice",
            "created_at": "2026-01-06T00:00:00Z",
            "updated_at": "2026-01-06T00:00:00Z",
            "project": "alpha",
            "workspace": "workspace",
            "access": 0,
            "is_locked": False,
            "is_favorite": False,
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
        if route.request.method == "DELETE":
            self.deletions.append(path)
        if path == API + "pages/" and route.request.method == "POST":
            return route.fulfill(json={**self.doc, "id": "created", **route.request.post_data_json})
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
        workspace = {"id": "workspace", "slug": "acme", "name": "Acme", "role": 20, "owner": user}
        alpha = {
            "id": "alpha",
            "name": "Alpha project",
            "identifier": "A",
            "workspace": "workspace",
            "is_member": True,
            "member_role": 20,
            "network": 2,
            "cycle_view": True,
            "module_view": True,
            "issue_views_view": True,
            "page_view": True,
            "inbox_view": True,
            "sort_order": 1,
            "created_at": "2026-01-06T00:00:00Z",
        }
        beta = {
            **alpha,
            "id": "beta",
            "name": "Beta project",
            "identifier": "B",
            "sort_order": 2,
            "member_role": 10,
            "cycle_view": False,
            "page_view": False,
            "inbox_view": False,
        }
        inbox = {"id": "triage", "project": "alpha", "name": "Inbox", "pending_issue_count": 3}
        if path == API + "issues/task/" and route.request.method == "PATCH":
            self.issue.update(route.request.post_data_json)
        if path == API + "pages/doc/lock/" and route.request.method == "POST":
            self.doc["is_locked"] = True
        fixtures = {
            API + "issues/task/": self.issue,
            API + "issues/task/sub-issues/": {"sub_issues": [], "state_distribution": {}},
            API + "issues/task/issue-relation/": {
                "relates_to": [],
                "blocking": [],
                "blocked_by": [],
                "duplicate": [],
            },
            API + "pages/": [self.doc],
            API + "pages/doc/": self.doc,
            API + "pages/doc/lock/": self.doc,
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
            API + "members/": [{"id": "member", "member": "alice", "role": 20, "project": "alpha"}],
            "/api/workspaces/acme/members/": [
                {"id": "member", "member": user, "role": 20, "workspace": "workspace"}
            ],
            API + "issue-labels/": [
                {"id": "fix", "project_id": "alpha", "name": "Repair", "color": "#001122", "sort_order": 1}
            ],
            API + "cycles/": [
                {"id": "sprint", "project": "alpha", "name": "Current sprint"},
                {"id": "old", "project": "alpha", "name": "Past sprint", "end_date": "2020-01-01"},
            ],
            API + "modules/": [{"id": "unit", "project": "alpha", "name": "Support module"}],
            "/api/workspaces/acme/search/": {
                "results": {"issue": [self.issue] if "printer" in url.query else [], "unknown": None}
            },
            "/api/instances/": {"is_setup_done": True, "is_signup_screen_visited": True},
            "/api/instances/admins/": [{"user_detail": user}],
            "/api/configs/": {"email_password_login": True},
            "/api/auth/csrf/": {"csrf_token": "session-test", "user": {"id": user["id"]}},
            "/api/users/me/": user,
            "/api/users/me/instance-admin/": {"is_instance_admin": True},
            "/api/users/me/workspaces/": [workspace],
            "/api/users/me/settings/": {"workspace": {"last_workspace_slug": "acme"}},
            "/api/users/me/workspaces/acme/project-roles/": {"alpha": 20, "beta": 10},
            "/api/workspaces/acme/": workspace,
            "/api/workspaces/acme/workspace-members/me/": {"role": 20, "member": user},
            "/api/workspaces/acme/projects/": [alpha, beta],
            "/api/workspaces/acme/projects/alpha/": alpha,
            "/api/workspaces/acme/projects/beta/": beta,
            "/api/workspaces/acme/projects/alpha/inboxes/": [inbox],
            "/api/workspaces/acme/projects/alpha/inboxes/triage/": inbox,
        }
        if path.endswith("project-members/me/"):
            data = {"role": 10 if "/beta/" in path else 20, "member": user}
        elif path.endswith("user-properties/"):
            data = {"filters": {}, "display_filters": {"layout": "list"}, "display_properties": {}}
        elif path.rstrip("/").endswith("/users/notifications"):
            data = {"results": [], "total_count": 0}
        else:
            data = fixtures.get(path, [])
        route.fulfill(json=data)

    def visit(self, section="issues"):
        self.page.goto(BASE + PROJECT + section, wait_until="networkidle")
        expect(self.page.get_by_text("Alpha project", exact=True).first).to_be_visible()

    def open(self, shortcut="Control+k"):
        self.page.keyboard.press(shortcut)
        expect(self.search).to_be_focused()

    def select(self, label):
        self.search.fill(label)
        expect(self.selected).to_contain_text(label, ignore_case=True)
        self.page.keyboard.press("Enter")

    def test_navigation_and_permissions(self):
        self.visit()
        self.open()
        expect(self.selected).to_contain_text("Create new issue")
        self.page.keyboard.press("ArrowDown")
        expect(self.selected).to_contain_text("Create new project")
        self.select("Switch project")
        expect(self.search).to_have_value("")
        self.page.keyboard.press("Escape")
        expect(self.search).to_have_attribute("placeholder", "Type a command or search...")
        self.select("Switch project")
        self.select("Beta project")
        self.page.wait_for_url(BASE + "/acme/projects/beta/issues")
        expect(self.page.get_by_text("Beta project", exact=True).first).to_be_visible()
        self.open("Meta+k")
        for label in ("Create new issue", "Create new module", "Go to Pages", "Go to Cycles"):
            expect(self.page.locator("[cmdk-item]").filter(has_text=label)).to_have_count(0)
        self.select("Go to Modules")
        self.page.wait_for_url(BASE + "/acme/projects/beta/modules")

    def test_create_sidebar_and_reset(self):
        self.visit()
        self.open()
        self.select("Collapse sidebar")
        self.open()
        expect(self.page.locator("[cmdk-item]").filter(has_text="Expand sidebar")).to_be_visible()
        self.select("Change interface theme")
        self.page.keyboard.press("Backspace")
        expect(self.search).to_have_attribute("placeholder", "Type a command or search...")
        self.page.keyboard.press("Control+k")
        expect(self.search).to_have_count(0)
        self.open()
        self.select("Create new page")
        expect(self.search).to_have_count(0)
        expect(self.page.get_by_role("textbox", name="Title")).to_be_focused()
        self.page.keyboard.press("Control+k")
        expect(self.search).to_have_count(0)

        self.page.keyboard.type("New project notes")
        with self.page.expect_request(
            lambda req: req.method == "POST" and req.url.endswith("alpha/pages/")
        ) as created:
            self.page.keyboard.press("Enter")
        self.assertEqual(created.value.post_data_json["name"], "New project notes")

    def test_issue_forms_and_delete_cancel(self):
        # Use the HTML input fallback so Playwright can observe the file chooser.
        self.page.add_init_script("delete window.showOpenFilePicker")
        self.visit("issues/task")
        self.open()
        self.select("Add issue link")
        expect(self.page.get_by_placeholder("https://...")).to_be_focused()
        self.page.keyboard.press("Escape")
        expect(self.page.get_by_role("dialog")).to_have_count(0)
        self.open()
        self.select("Add comment")
        expect(self.page.locator('[data-command-comment] [contenteditable="true"]').first).to_be_focused()
        self.open()
        with self.page.expect_file_chooser():
            self.select("Attach file")
        self.open()
        self.select("Delete issue")
        expect(self.page.get_by_role("heading", name="Delete Issue")).to_be_visible()
        self.page.keyboard.press("Escape")
        expect(self.page.get_by_role("dialog")).to_have_count(0)
        self.assertEqual(self.deletions, [])
        self.open()
        self.select("Create sub-issue")
        expect(self.page.get_by_placeholder("Issue Title")).to_be_visible()

    def test_escape_while_palette_restores_editor_focus(self):
        self.visit("issues/task")
        self.open()
        self.select("Add comment")
        editor = self.page.locator('[data-command-comment] [contenteditable="true"]').first
        expect(editor).to_be_focused()
        self.open()
        self.select("Delete issue")
        dialog = self.page.get_by_role("dialog")
        expect(dialog.get_by_role("heading", name="Delete Issue")).to_be_visible()
        # Reproduce the key landing in the editor during the palette-to-dialog handoff.
        editor.evaluate("""el => {
            el.addEventListener('keydown', event => event.preventDefault(), { once: true });
            el.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }));
        }""")
        expect(dialog).to_have_count(0)
        self.assertEqual(self.deletions, [])

    def test_assignment_and_search_failure(self):
        self.visit("issues/task")
        self.page.route("**/search/**", lambda route: route.fulfill(status=503, json={}))
        self.open()
        self.search.fill("Assign to me")
        expect(self.page.get_by_text("Search unavailable.", exact=False)).to_be_visible()
        with self.page.expect_request(
            lambda req: req.method == "PATCH" and req.url.endswith("issues/task/")
        ) as patch:
            self.page.keyboard.press("Enter")
        self.assertEqual(patch.value.post_data_json["assignee_ids"], ["alice"])
        self.open()
        expect(self.page.locator("[cmdk-item]").filter(has_text="Assign to me")).to_have_count(0)
        self.select("Change assignees")
        with self.page.expect_request(
            lambda req: req.method == "PATCH" and req.url.endswith("issues/task/")
        ) as patch:
            self.select("Clear assignees")
        self.assertEqual(patch.value.post_data_json["assignee_ids"], [])

    def test_property_pickers(self):
        self.visit("issues/task")
        self.open()
        for command, item in (
            ("Change state", "Open"),
            ("Change cycle", "Current sprint"),
            ("Change modules", "Support module"),
            ("Change assignees", "Alice"),
        ):
            self.select(command)
            expect(self.page.locator("[cmdk-item]").filter(has_text=item)).to_be_visible()
            expect(self.page.locator("[cmdk-item]").filter(has_text="Past sprint")).to_have_count(0)
            self.page.keyboard.press("Escape")
        self.select("Change labels")
        with self.page.expect_request(
            lambda req: req.method == "PATCH" and req.url.endswith("issues/task/")
        ) as patch:
            self.select("Repair")
        self.assertEqual(patch.value.post_data_json["label_ids"], ["fix"])

    def test_search_and_issue_properties(self):
        self.visit()
        self.open()
        self.select("printer")
        self.page.wait_for_url(BASE + PROJECT + "issues/task")
        title = self.page.locator("[data-command-issue] textarea")
        expect(title).to_have_value("Fix printer")
        self.open()
        self.select("Rename issue")
        expect(title).to_be_focused()
        self.open("Meta+k")
        self.select("Change priority")
        with self.page.expect_request(
            lambda req: req.method == "PATCH" and req.url.endswith("issues/task/")
        ) as patch:
            self.select("Urgent")
        self.assertEqual(patch.value.post_data_json["priority"], "urgent")
        self.open()
        self.select("Change priority")
        expect(
            self.page.locator("[cmdk-item]").filter(has_text="Urgent").get_by_label("Selected")
        ).to_be_visible()
        self.page.keyboard.press("Escape")
        self.select("Change due date")
        self.search.fill("2027-02-29")
        expect(self.page.locator("[cmdk-item]")).to_have_count(0)
        with self.page.expect_request(
            lambda req: req.method == "PATCH" and req.url.endswith("issues/task/")
        ) as patch:
            self.select("2027-02-28")
        self.assertEqual(patch.value.post_data_json["target_date"], "2027-02-28")

    def test_page_visibility_archive_and_restore(self):
        self.visit("pages/doc")
        self.open()
        with self.page.expect_request(
            lambda req: req.method == "PATCH" and req.url.endswith("pages/doc/")
        ) as patch:
            self.select("Make page private")
        self.assertEqual(patch.value.post_data_json["access"], 1)
        self.open()
        expect(self.page.locator("[cmdk-item]").filter(has_text="Make page public")).to_be_visible()
        with self.page.expect_request(
            lambda req: req.method == "POST" and req.url.endswith("pages/doc/archive/")
        ):
            self.select("Archive page")
        self.open()
        expect(self.page.locator("[cmdk-item]").filter(has_text="Rename page")).to_have_count(0)
        self.select("Delete page")
        expect(self.selected).to_have_text("Cancel")
        self.page.keyboard.press("Enter")
        expect(self.search).to_have_attribute("placeholder", "Type a command or search...")
        self.assertEqual(self.deletions, [])
        with self.page.expect_request(
            lambda req: req.method == "POST" and req.url.endswith("pages/doc/unarchive/")
        ):
            self.select("Restore page")
        self.open()
        expect(self.page.locator("[cmdk-item]").filter(has_text="Rename page")).to_be_visible()

    def test_workspace_search_scope_and_return(self):
        self.visit()
        self.open()
        self.page.keyboard.press("Shift+Tab")
        switch = self.page.get_by_role("button", name="Search entire workspace")
        expect(switch).to_be_focused()
        self.page.keyboard.press("Enter")
        expect(self.search).to_be_focused()
        with self.page.expect_request(lambda req: "/acme/search/" in req.url) as search:
            self.search.fill("printer")
        self.assertIn("workspace_search=true", search.value.url)
        expect(self.selected).to_contain_text("Fix printer")
        self.search.fill("Change interface theme")
        expect(self.page.locator("[cmdk-item]").filter(has_text="Fix printer")).to_have_count(0)
        self.page.keyboard.press("Escape")
        self.open()
        expect(switch).to_have_attribute("aria-pressed", "false")
        expect(self.search).to_have_value("")

    def test_page_editor_and_lock(self):
        self.visit("pages/doc")
        title = self.page.locator(".page-renderer > input")
        expect(title).to_have_value("Project plan")
        self.open()
        self.select("Rename page")
        expect(title).to_be_focused()
        self.open()
        self.select("Edit page content")
        expect(self.page.locator('.page-renderer [contenteditable="true"]').first).to_be_focused()
        self.open()
        with self.page.expect_request(
            lambda req: req.method == "POST" and req.url.endswith("pages/doc/lock/")
        ):
            self.select("Lock page")
        self.open()
        expect(self.page.locator("[cmdk-item]").filter(has_text="Rename page")).to_have_count(0)
        expect(self.page.locator("[cmdk-item]").filter(has_text="Unlock page")).to_be_visible()


if __name__ == "__main__":
    unittest.main()

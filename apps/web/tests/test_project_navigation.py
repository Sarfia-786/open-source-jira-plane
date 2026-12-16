"""Chromium smoke tests for project navigation using local API fixtures.

Start a built Web app with yarn workspace web start. In another shell, install
Playwright for Python, run playwright install chromium and then run
python apps/web/tests/test_project_navigation.py. Set PLANE_TEST_URL for custom ports.
"""

import os
import unittest
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

BASE = os.getenv("PLANE_TEST_URL", "http://localhost:3000").rstrip("/")
PROJECT = "/acme/projects/alpha/"
PREFERENCE = "app_sidebar_collapsed"


class NavigationTests(unittest.TestCase):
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
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.nav = self.page.get_by_role("navigation", name="Project navigation")
        self.sidebar = self.page.get_by_role("complementary", name="Workspace navigation")
        self.drawer = self.page.get_by_role("dialog", name="Workspace navigation")

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def respond(self, route):
        url = urlsplit(route.request.url)
        if url.netloc != urlsplit(BASE).netloc:
            return route.abort()
        path = url.path
        if not path.startswith("/api/"):
            return route.continue_()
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
        fixtures = {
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
        self.page.goto(BASE + PROJECT + section, wait_until="domcontentloaded")
        expect(self.nav).to_be_visible()

    def button(self, name):
        return self.page.get_by_role("button", name=name, exact=True)

    def test_signed_out_deep_link_and_github_state(self):
        def anonymous(route):
            path = urlsplit(route.request.url).path
            responses = {
                "/api/instances/": {"is_setup_done": True, "is_signup_screen_visited": True},
                "/api/configs/": {"email_password_login": True, "github_client_id": "test-app"},
                "/api/auth/csrf/": {"csrf_token": "test-token", "user": None},
                "/api/social-auth/github/state/": {"state": "test-state"},
            }
            if path not in responses:
                return route.fulfill(status=401, json={"error": "Sign in"})
            return route.fulfill(json=responses[path])

        self.page.route(BASE + "/api/**", anonymous)
        destination = PROJECT + "issues?priority=high&priority=low#notes"
        self.page.goto(BASE + destination)
        github = self.page.get_by_role("button", name="with GitHub")
        expect(github).to_be_visible()
        self.assertEqual(parse_qs(urlsplit(self.page.url).query)["next_path"], [destination])
        # The catch-all handler blocks outbound traffic, including this redirect.
        with self.page.expect_request("https://github.com/login/oauth/authorize?*") as redirect:
            github.click(no_wait_after=True)
        query = parse_qs(urlsplit(redirect.value.url).query)
        self.assertEqual(query["state"], ["test-state"])
        self.assertEqual(query["client_id"], ["test-app"])

    def test_keyboard_and_mouse(self):
        self.visit()
        expect(
            self.page.get_by_text("Create an issue and assign it to someone, even yourself")
        ).to_be_visible()
        links = self.nav.get_by_role("link")
        expect(links).to_have_count(7)
        expect(self.nav.locator('[aria-current="page"]')).to_have_text("Work Items")
        links.first.focus()
        for key, index in [("ArrowLeft", 5), ("Home", 0), ("End", 5), ("ArrowRight", 0), ("ArrowRight", 1)]:
            self.page.keyboard.press(key)
            expect(links.nth(index)).to_be_focused()
        expect(self.page).to_have_url(BASE + PROJECT + "issues")
        self.page.keyboard.press("Enter")
        expect(self.page).to_have_url(BASE + PROJECT + "cycles")
        expect(self.nav.locator('[aria-current="page"]')).to_have_text("Cycles")
        for label, route in [
            ("Modules", "modules"),
            ("Views", "views"),
            ("Pages", "pages"),
            ("Intake", "inbox/triage"),
            ("Work Items", "issues"),
        ]:
            self.nav.get_by_role("link", name=label).click()
            expect(self.page).to_have_url(BASE + PROJECT + route)
            expect(self.nav.locator('[aria-current="page"]')).to_contain_text(label)

    def test_project_switch_and_flags(self):
        self.visit("inbox/triage")
        expect(self.nav.locator('[aria-current="page"]')).to_contain_text("Intake")
        expect(self.nav.get_by_role("link", name="Intake")).to_contain_text("3")
        expect(self.sidebar.get_by_role("link", name="Cycles", exact=True)).to_have_count(0)
        self.sidebar.get_by_role("link", name="Beta project").click()
        expect(self.page).to_have_url(BASE + "/acme/projects/beta/issues")
        expect(self.nav.get_by_role("link")).to_have_text(["Work Items", "Modules", "Views"])
        self.page.goto(BASE + "/acme/projects")
        expect(self.sidebar).to_be_visible()
        expect(self.nav).to_have_count(0)

    def test_preference_survives_reload_resize_and_shortcut(self):
        self.visit()
        self.button("Collapse sidebar").click()
        expect(self.button("Expand sidebar")).to_have_attribute("aria-expanded", "false")
        self.page.reload()
        expect(self.button("Expand sidebar")).to_be_visible()
        self.page.keyboard.press("Control+b")
        expect(self.button("Collapse sidebar")).to_be_visible()
        self.page.set_viewport_size({"width": 390, "height": 844})
        self.button("Open sidebar").click()
        expect(self.drawer).to_be_visible()
        self.page.set_viewport_size({"width": 768, "height": 844})
        expect(self.button("Collapse sidebar")).to_be_visible()
        self.page.reload()
        expect(self.button("Collapse sidebar")).to_be_visible()
        self.assertEqual(self.page.evaluate("key => localStorage.getItem(key)", PREFERENCE), "false")

    def test_collapsed_project_links_and_mobile_reload(self):
        self.visit()
        self.button("Your projects").click()
        self.button("Collapse sidebar").click()
        self.sidebar.get_by_role("link", name="Beta project").click()
        expect(self.page).to_have_url(BASE + "/acme/projects/beta/issues")
        expect(self.nav.get_by_role("link", name="Project settings")).to_have_count(0)
        self.page.set_viewport_size({"width": 375, "height": 800})
        self.button("Open sidebar").click()
        expect(self.drawer).to_be_visible()
        self.page.reload()
        expect(self.button("Open sidebar")).to_have_attribute("aria-expanded", "false")
        expect(self.drawer).to_have_count(0)
        self.page.set_viewport_size({"width": 1024, "height": 768})
        expect(self.button("Expand sidebar")).to_be_visible()
        self.assertEqual(self.page.evaluate("key => localStorage.getItem(key)", PREFERENCE), "true")

    def test_mobile_drawer_and_overflow(self):
        self.page.set_viewport_size({"width": 360, "height": 800})
        self.visit()
        opener = self.button("Open sidebar")
        opener.focus()
        self.page.keyboard.press("Enter")
        expect(self.drawer).to_be_visible()
        self.page.keyboard.press("Escape")
        expect(self.drawer).to_be_hidden()
        expect(opener).to_be_focused()
        opener.click()
        self.button("Notifications").click()
        self.button("Back to sidebar").click()
        expect(self.button("Back to sidebar")).to_be_hidden()
        expect(self.drawer).to_be_visible()
        self.page.mouse.click(354, 300)
        expect(self.drawer).to_be_hidden()
        self.nav.get_by_role("link").first.focus()
        self.page.keyboard.press("End")
        intake = self.nav.get_by_role("link", name="Intake")
        expect(intake).to_be_focused()
        expect(intake).to_be_in_viewport(ratio=0.95)
        self.page.keyboard.press("Home")
        expect(self.nav.get_by_role("link").first).to_be_in_viewport(ratio=0.95)
        self.button("Scroll project tabs right").click()
        expect(self.button("Scroll project tabs left")).to_be_enabled()
        self.nav.get_by_role("link", name="Pages").click()
        expect(self.page).to_have_url(BASE + PROJECT + "pages")
        self.page.reload()
        expect(self.nav.locator('[aria-current="page"]')).to_be_in_viewport(ratio=0.95)
        self.button("Open sidebar").tap()
        self.drawer.get_by_role("link", name="Beta project").tap()
        expect(self.drawer).to_be_hidden()
        expect(self.page).to_have_url(BASE + "/acme/projects/beta/issues")

    def test_profile_and_instance_use_the_same_preference(self):
        self.visit()
        self.button("Collapse sidebar").click()
        for path, label in [
            ("/profile/preferences/theme", "Profile navigation"),
            ("/god-mode", "Instance navigation"),
        ]:
            with self.subTest(path=path):
                self.page.goto(BASE + path)
                expect(self.button("Expand sidebar")).to_be_visible()
                self.page.set_viewport_size({"width": 360, "height": 800})
                self.button("Open sidebar").click()
                drawer = self.page.get_by_role("dialog", name=label)
                expect(drawer).to_be_visible()
                self.button("Close sidebar").click()
                expect(drawer).to_be_hidden()
                self.page.set_viewport_size({"width": 1100, "height": 800})
                self.button("Expand sidebar").click()
                self.button("Collapse sidebar").click()
                expect(self.button("Expand sidebar")).to_be_visible()

    def test_storage_failure(self):
        self.page.add_init_script("""
          for (const method of ['getItem', 'setItem']) {
            const original = Storage.prototype[method];
            Storage.prototype[method] = function(key, ...args) {
              if (key === 'app_sidebar_collapsed') throw new DOMException('Storage disabled');
              return original.call(this, key, ...args);
            }
          }
        """)
        self.visit()
        self.button("Collapse sidebar").click()
        self.button("Expand sidebar").click()
        expect(self.button("Collapse sidebar")).to_be_visible()


if __name__ == "__main__":
    unittest.main()

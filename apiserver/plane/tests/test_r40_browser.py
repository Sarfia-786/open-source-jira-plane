"""Use a real authenticated browser, production SPA and live Django workspace."""

import os
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from urllib.parse import urlsplit

from django.conf import settings
from django.core.management import call_command
from django.db import connections
from django.test import LiveServerTestCase
from playwright.sync_api import expect, sync_playwright

from plane.db.models import User, Workspace, WorkspaceMember
from plane.db.models.workspace import WorkspaceRole
from plane.license.models import Instance
from plane.r40_isolated.registry import PLUGINS


class RoadmapBrowserTests(LiveServerTestCase):
    host = "127.0.0.1"

    def test_workspace_roadmap_search_retry_and_permission_change(self):
        web = os.environ["PLANE_TEST_WEB_URL"].rstrip("/")
        call_command("register_instance", "test", stdout=StringIO())
        call_command("configure_instance", stdout=StringIO())
        Instance.objects.update(
            is_setup_done=True,
            is_signup_screen_visited=True,
            is_telemetry_enabled=False,
        )
        user = User.objects.create(
            username="roadmap",
            email="roadmap@example.test",
            first_name="Workspace",
            display_name="Workspace",
            is_email_verified=True,
            is_onboarded=True,
            is_tour_completed=True,
            onboarding_step=dict.fromkeys(
                (
                    "profile_complete",
                    "workspace_create",
                    "workspace_join",
                    "invite_team",
                ),
                True,
            ),
        )
        workspace = Workspace.objects.create(name="Roadmap", slug="roadmap", owner=user)
        membership = WorkspaceMember.objects.create(
            member=user, workspace=workspace, role=WorkspaceRole.ADMIN
        )
        user.last_workspace_id = workspace.pk
        user.save()
        self.client.force_login(user)
        errors = []

        def demote():
            try:
                return WorkspaceMember.objects.filter(pk=membership.pk).update(
                    role=WorkspaceRole.VIEWER
                )
            finally:
                connections.close_all()

        def forward(route):
            url = urlsplit(route.request.url)
            if url.netloc != urlsplit(web).netloc:
                return route.abort()
            if not url.path.startswith("/api/"):
                return route.continue_()
            path = url.path + ("?" + url.query if url.query else "")
            route.fulfill(response=route.fetch(url=self.live_server_url + path))

        with sync_playwright() as runner:
            browser = runner.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
            page = browser.new_page()
            page.set_default_timeout(12000)
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.context.add_cookies(
                [
                    {
                        "url": web,
                        "name": settings.SESSION_COOKIE_NAME,
                        "value": self.client.cookies[
                            settings.SESSION_COOKIE_NAME
                        ].value,
                    }
                ]
            )
            page.route("**/*", forward)
            page.route(
                "**/api/workspaces/roadmap/r40-hub/",
                lambda r: r.fulfill(status=503),
                times=1,
            )
            page.goto(web + "/roadmap/r40-hub/")
            page.get_by_role("button", name="Try again").click()
            cards = page.get_by_role("article")
            expect(cards).to_have_count(16, timeout=12000)
            expected = [
                p.manifest.feature_id
                for p in PLUGINS
                if p.enabled and set(p.roles).intersection({"owner", "admin"})
            ]
            expect(cards.get_by_role("link")).to_have_count(len(expected))
            for identifier in expected:
                expect(cards.get_by_role("link", name=identifier)).to_be_visible()
            page.goto(web + "/roadmap/r40-hub/?feature=unknown")
            expect(
                page.get_by_text("This feature is unavailable in this workspace.")
            ).to_be_visible()
            page.get_by_role("link", name="Back to roadmap").click()
            box = page.get_by_role("searchbox", name="Search planned features")
            box.fill(" R40-f80 ")
            expect(cards).to_have_count(1)
            expect(cards).to_contain_text("Batch 16")
            box.fill("unmatched filter")
            expect(page.get_by_text("No features match", exact=False)).to_be_visible()
            page.reload()
            expect(cards).to_have_count(16, timeout=12000)
            # The sync Playwright driver runs its own loop on the test thread.
            with ThreadPoolExecutor(max_workers=1) as pool:
                self.assertEqual(pool.submit(demote).result(timeout=10), 1)
            page.reload()
            expect(
                page.get_by_text("Only members of this workspace", exact=False)
            ).to_be_visible(timeout=12000)
            expect(cards).to_have_count(0)
            browser.close()
        self.assertEqual(errors, [])

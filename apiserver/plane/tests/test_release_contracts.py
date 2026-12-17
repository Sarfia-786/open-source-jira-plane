"""Production clients and the actual Django API, with a disposable database."""

import os
from io import StringIO
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.core.management import call_command
from django.db import connection
from django.test import LiveServerTestCase, TestCase, override_settings
from django.test.utils import CaptureQueriesContext

from plane.db.models import (
    Inbox,
    InboxIssue,
    Issue,
    Project,
    ProjectDeployBoard,
    ProjectMember,
    State,
    User,
    Workspace,
    WorkspaceMember,
)
from plane.license.models import Instance

WEB = os.environ.get("PLANE_TEST_WEB_URL", "").rstrip("/")


class PublicConfigurationTests(TestCase):
    @patch.dict(os.environ, {"ENABLE_EMAIL_PASSWORD": "1", "POSTHOG_ENABLED": "0"})
    def test_anonymous_web_and_mobile_contracts(self):
        flags = {
            "email_password_login",
            "magic_login",
            "is_smtp_configured",
            "has_unsplash_configured",
            "has_openai_configured",
        }
        optional = {"google_client_id", "posthog_api_key", "posthog_host"}
        for url, extras in (
            (
                "/api/configs/",
                {"github_client_id", "github_app_name", "slack_client_id"},
            ),
            (
                "/api/mobile-configs/",
                {"google_server_client_id", "google_ios_client_id"},
            ),
        ):
            with self.subTest(url=url):
                with CaptureQueriesContext(connection) as queries:
                    response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertLessEqual(
                    len(queries), 8, "Public bootstrap should batch configuration reads"
                )
                self.assertEqual(response.headers["Cache-Control"], "no-store")
                self.assertTrue(
                    response.headers["Content-Type"].startswith("application/json")
                )
                data = response.json()
                self.assertEqual(
                    set(data), flags | optional | extras | {"file_size_limit"}
                )
                for key in flags:
                    self.assertIs(type(data[key]), bool)
                for key in optional | extras:
                    self.assertIsInstance(data[key], (str, type(None)))
                self.assertIs(data["email_password_login"], True)
                self.assertIsNone(data["posthog_api_key"])
                self.assertIsNone(data["posthog_host"])
                self.assertGreater(data["file_size_limit"], 0)


@override_settings(CSRF_TRUSTED_ORIGINS=[WEB] if WEB else [])
class PublishedIntakeTests(LiveServerTestCase):
    host = "127.0.0.1"

    def proxy(self, route):
        url = urlsplit(route.request.url)
        if url.netloc != urlsplit(WEB).netloc:
            return route.abort()
        if not url.path.startswith("/api/"):
            return route.continue_()
        path = url.path + ("?" + url.query if url.query else "")
        route.fulfill(response=route.fetch(url=self.live_server_url + path))

    @patch.dict(
        os.environ, {"ENABLE_EMAIL_PASSWORD": "1", "ENABLE_MAGIC_LINK_LOGIN": "0"}
    )
    def test_acceptance_and_signin_across_both_clients(self):
        self.assertTrue(
            WEB, "Start production Web and Space and export PLANE_TEST_WEB_URL"
        )
        from playwright.sync_api import expect, sync_playwright

        call_command("register_instance", "test", stdout=StringIO())
        call_command("configure_instance", stdout=StringIO())
        Instance.objects.update(
            is_setup_done=True,
            is_signup_screen_visited=True,
            is_telemetry_enabled=False,
        )
        password = "Only-for-local-tests-249!"
        user = User.objects.create(
            username="member",
            email="member@example.org",
            first_name="Member",
            display_name="Member",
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
        workspace = Workspace.objects.create(name="Team", slug="team", owner=user)
        user.set_password(password)
        user.last_workspace_id = workspace.id
        user.save()
        WorkspaceMember.objects.create(workspace=workspace, member=user, role=20)
        project = Project.objects.create(
            name="Alpha", identifier="ALPHA", workspace=workspace, inbox_view=True
        )
        ProjectMember.objects.create(project=project, member=user, role=20)
        ready = State.objects.create(
            project=project,
            name="Todo",
            group="unstarted",
            default=True,
            color="#009966",
        )
        inbox = Inbox.objects.create(project=project, name="Requests", is_default=True)
        ProjectDeployBoard.objects.create(project=project, inbox=inbox)
        Issue.objects.create(project=project, name="Already visible", state=ready)
        base = f"/team/projects/{project.id}/"
        ticket = "Website needs keyboard support"

        errors = []
        with sync_playwright() as runner:
            browser = runner.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))

            def tab():
                page = browser.new_page()
                page.route("**/*", self.proxy)
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                page.set_default_timeout(12000)
                return page

            def login(page, destination):
                page.locator('input[type="email"]').first.fill(user.email)
                page.locator('input[type="password"]').first.fill(password)
                page.locator('input[type="password"]').first.press("Enter")
                page.wait_for_url(WEB + destination)

            staff, public = tab(), tab()
            api = staff.request
            csrf = api.get(self.live_server_url + "/api/auth/csrf/").json()[
                "csrf_token"
            ]
            result = api.post(
                self.live_server_url + "/api/sign-in/",
                data={"email": user.email, "password": password},
                headers={"Origin": WEB, "X-CSRFToken": csrf},
            )
            self.assertEqual(result.status, 200)
            created = api.post(
                self.live_server_url
                + "/api/workspaces"
                + base
                + f"inboxes/{inbox.id}/inbox-issues/?expand=issue_inbox",
                data={"issue": {"name": ticket}},
                headers={"Origin": WEB, "X-CSRFToken": result.json()["csrf_token"]},
            )
            self.assertEqual(created.status, 200)
            pending = created.json()
            self.assertEqual(pending["issue_inbox"][0]["status"], -2)
            board = f"/spaces/team/{project.id}?ref=a%2Bb"
            public.goto(WEB + board + "#notes")
            expect(
                public.get_by_text("Already visible", exact=True).first
            ).to_be_visible()
            expect(public.get_by_text(ticket, exact=True)).to_have_count(0)
            staff.goto(WEB + base + "issues/")
            expect(
                staff.get_by_text("Already visible", exact=True).first
            ).to_be_visible()
            expect(staff.get_by_text(ticket, exact=True)).to_have_count(0)
            staff.goto(WEB + base + f"inbox/{inbox.id}?inboxIssueId={pending['id']}")
            expect(staff.get_by_text("Pending", exact=True).first).to_be_visible()
            staff.get_by_role("button", name="Accept", exact=True).click()
            staff.get_by_role("button", name="Accept Issue", exact=True).click()
            expect(staff.get_by_text("Accepted", exact=True).first).to_be_visible()
            public.reload()
            expect(public.get_by_text(ticket, exact=True).first).to_be_visible()
            target = board + "&board=list#notes"
            public.wait_for_url(WEB + target)
            public.get_by_title("kanban", exact=True).first.click()
            public.wait_for_url(WEB + target.replace("board=list", "board=kanban"))
            public.go_back()
            public.wait_for_url(WEB + target)
            link = public.get_by_role("link", name="Sign in", exact=True)
            self.assertEqual(
                parse_qs(urlsplit(link.get_attribute("href")).query)["next_path"],
                [target.removeprefix("/spaces")],
            )
            link.click()
            login(public, target)
            anon = tab()
            private = base + "issues/?board=list&ref=a%2Bb#notes"
            anon.goto(WEB + private)
            login(anon, private)
            for page in (public, anon):
                expect(page.get_by_text(ticket, exact=True).first).to_be_visible()
                page.reload()
                expect(page.get_by_text(ticket, exact=True).first).to_be_visible()
            browser.close()
        self.assertEqual(errors, [])
        entry = InboxIssue.objects.get()
        self.assertEqual(entry.status, 1)
        self.assertEqual(entry.issue.state_id, ready.id)

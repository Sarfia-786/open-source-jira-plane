"""Opt-in browser test against the built Web client and a disposable Django database."""

import os
from base64 import b64encode
from io import StringIO
from socketserver import StreamRequestHandler, TCPServer
from threading import Thread
from unittest import skipUnless
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.core.management import call_command
from django.test import LiveServerTestCase, override_settings

from plane.license.models import Instance
from plane.license.utils.instance_value import get_email_configuration

WEB = os.environ.get("PLANE_TEST_WEB_URL", "").rstrip("/")


class Relay(StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(5)
        self.wfile.write(b"220 Local test relay\r\n")
        while line := self.rfile.readline(1024):
            command = line.split(b" ", 1)[0].strip().lower()
            self.server.commands.append(command)
            if command == b"quit":
                self.wfile.write(b"221 Bye\r\n")
                return
            if command == b"ehlo":
                self.wfile.write(b"250-test.example.org\r\n250 AUTH PLAIN\r\n")
            elif line.strip() == b"AUTH PLAIN " + b64encode(
                b"\0mailer\0test-relay-password"
            ):
                self.wfile.write(b"235 Authenticated\r\n")
            else:
                self.wfile.write(b"535 Rejected\r\n")
                return


@skipUnless(WEB, "Set PLANE_TEST_WEB_URL to a local production Web build.")
@override_settings(
    CSRF_TRUSTED_ORIGINS=[WEB] if WEB else [],
    EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
class PortalTests(LiveServerTestCase):
    host = "127.0.0.1"

    def proxy(self, route):
        url = urlsplit(route.request.url)
        if url.netloc != urlsplit(WEB).netloc:
            # Never contact a third party from this test.
            return route.abort()
        if not url.path.startswith("/api/"):
            return route.continue_()
        path = url.path + ("?" + url.query if url.query else "")
        response = route.fetch(url=self.live_server_url + path)
        route.fulfill(response=response)

    @patch.dict(
        os.environ,
        {
            "EMAIL_HOST": "",
            "EMAIL_HOST_USER": "",
            "EMAIL_HOST_PASSWORD": "",
            "ENABLE_MAGIC_LINK_LOGIN": "0",
            "GITHUB_CLIENT_ID": "",
            "GITHUB_CLIENT_SECRET": "",
            "GOOGLE_CLIENT_ID": "",
            "WORKSPACE_CREATION": "all",
            "GITHUB_APP_NAME": "",
        },
    )
    def test_first_admin_to_live_settings(self):
        from playwright.sync_api import expect, sync_playwright

        call_command("register_instance", "test", stdout=StringIO())
        call_command("configure_instance", stdout=StringIO())
        relay = TCPServer(("127.0.0.1", 0), Relay)
        relay.commands = []
        Thread(target=relay.serve_forever, daemon=True).start()
        self.addCleanup(relay.server_close)
        self.addCleanup(relay.shutdown)

        with sync_playwright() as runner:
            browser = runner.chromium.launch(
                executable_path=os.environ.get("CHROMIUM_PATH")
            )
            page = browser.new_page()
            page.set_default_timeout(8000)
            page.route("**/*", self.proxy)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))

            def button(label):
                return page.get_by_role("button", name=label, exact=True)

            def navigate(label):
                if page.viewport_size["width"] < 768:
                    button("Open sidebar").click()
                    expect(
                        page.get_by_role("dialog", name="Instance navigation")
                    ).to_be_visible()
                page.get_by_role("link", name=label, exact=True).click()
                expect(page.get_by_role("heading", level=1, name=label)).to_be_visible()

            def save():
                button("Save changes").click()
                expect(page.get_by_role("status")).to_contain_text("saved")

            page.goto(WEB + "/god-mode")
            page.get_by_label("Admin email").fill("operator@example.org")
            page.get_by_label("Password", exact=True).fill("test-admin-private-324")
            button("Set up instance").click()
            page.get_by_label("Instance name").fill("Northwind")
            page.get_by_label("Allow usage analytics").uncheck()
            save()
            expect(page.get_by_text("operator@example.org")).to_be_visible()

            button("Collapse sidebar").click()
            expect(button("Expand sidebar")).to_be_visible()
            page.set_viewport_size({"width": 360, "height": 800})
            button("Open sidebar").click()
            drawer = page.get_by_role("dialog", name="Instance navigation")
            expect(
                drawer.get_by_role("link", name="Email", exact=True)
            ).to_be_visible()
            button("Close sidebar").click()
            expect(drawer).to_be_hidden()
            page.set_viewport_size({"width": 1280, "height": 800})
            button("Expand sidebar").click()

            navigate("Email")
            page.get_by_label("SMTP host").fill("127.0.0.1")
            page.get_by_label("SMTP port").fill(str(relay.server_address[1]))
            page.get_by_label("Use STARTTLS").uncheck()
            page.get_by_label("Sender address").fill("help@example.org")
            save()
            button("Check connection").click()
            expect(page.get_by_role("status")).to_contain_text("Connected")
            self.assertEqual(relay.commands, [b"quit"])

            # Switch the same running connection check from relay to authenticated SMTP.
            page.get_by_label("Username").fill("mailer")
            page.get_by_label("SMTP password", exact=True).fill("test-relay-password")
            save()
            button("Check connection").click()
            expect(page.get_by_role("status")).to_contain_text("Connected")
            self.assertEqual(relay.commands, [b"quit", b"ehlo", b"auth", b"quit"])
            page.reload()
            expect(page.get_by_label("SMTP password", exact=True)).to_have_value("")
            expect(page.get_by_label("Remove saved SMTP password")).to_be_visible()
            expect(page.get_by_label("SMTP host")).to_have_value("127.0.0.1")

            navigate("Sign-in and OAuth")
            page.get_by_label("Google client ID", exact=True).fill(
                "abc.apps.example.org"
            )
            page.get_by_label("GitHub client ID").fill("demo-github")
            button("Save changes").click()
            expect(page.get_by_role("alert").filter(has_text="GitHub")).to_be_visible()
            page.get_by_label("GitHub client secret", exact=True).fill(
                "secret-test-only"
            )
            save()
            page.reload()
            expect(page.get_by_label("GitHub client ID")).to_have_value("demo-github")
            expect(page.get_by_label("GitHub client secret", exact=True)).to_have_value(
                ""
            )
            expect(
                page.get_by_label("Remove saved GitHub client secret")
            ).to_be_visible()

            page.set_viewport_size({"width": 390, "height": 844})
            navigate("Workspaces")
            page.get_by_label("Who can create workspaces?").select_option("admins")
            save()
            page.reload()
            expect(page.get_by_label("Who can create workspaces?")).to_have_value(
                "admins"
            )
            navigate("Environment")
            page.get_by_label("GitHub app name").fill("northwind-app")
            save()

            guest = browser.new_page()
            guest.route("**/*", self.proxy)
            github = guest.get_by_role("button", name="with GitHub")
            for path in ("/", "/accounts/sign-up"):
                guest.goto(WEB + path)
                expect(github).to_be_visible()
            # The session client obtains a one-time state before redirecting.
            # The route handler blocks the external request.
            with guest.expect_request(
                "https://github.com/login/oauth/authorize?*"
            ) as redirect:
                github.click(no_wait_after=True)
            query = parse_qs(urlsplit(redirect.value.url).query)
            self.assertEqual(query["client_id"], ["demo-github"])
            self.assertTrue(query["state"][0])
            navigate("Sign-in and OAuth")
            page.get_by_label("GitHub client ID").fill("")
            page.get_by_label("Remove saved GitHub client secret").check()
            save()
            guest.goto(WEB + "/accounts/sign-up")
            expect(guest.get_by_role("button", name="Create account")).to_be_visible()
            expect(github).to_have_count(0)
            self.assertEqual(errors, [])
            browser.close()

        self.assertFalse(Instance.objects.get().is_telemetry_enabled)
        self.assertEqual(Instance.objects.get().instance_name, "Northwind")
        self.assertEqual(get_email_configuration()[0], "127.0.0.1")

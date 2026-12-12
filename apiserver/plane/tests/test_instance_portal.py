"""Opt-in browser test against the built Web client and a disposable Django database."""

import os
import re
from io import StringIO
from socketserver import StreamRequestHandler, TCPServer
from threading import Thread
from unittest import skipUnless
from urllib.parse import urlsplit

from django.core.management import call_command
from django.test import LiveServerTestCase, override_settings

from plane.license.models import Instance
from plane.license.utils.instance_value import get_email_configuration

WEB = os.environ.get("PLANE_TEST_WEB_URL", "").rstrip("/")


class Relay(StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(5)
        self.wfile.write(b"220 Local test relay\r\n")
        self.server.commands.append(self.rfile.readline().strip())
        self.wfile.write(b"221 Bye\r\n")


@skipUnless(WEB, "Set PLANE_TEST_WEB_URL to a local production Web build.")
@override_settings(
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

            navigate("Email")
            page.get_by_label("SMTP host").fill("127.0.0.1")
            page.get_by_label("SMTP port").fill(str(relay.server_address[1]))
            page.get_by_label("Use STARTTLS").uncheck()
            page.get_by_label("Sender address").fill("help@example.org")
            page.get_by_label("Username").fill("")
            clear = page.get_by_label("Remove saved SMTP password")
            if clear.count():
                clear.check()
            save()
            button("Check connection").click()
            expect(page.get_by_role("status")).to_contain_text("Connected")
            self.assertEqual(relay.commands, [b"quit"])
            page.reload()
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
            self.assertEqual(errors, [])

            guest = browser.new_page()
            guest.route("**/*", self.proxy)
            guest.goto(WEB + "/")
            expect(
                guest.locator('a[href^="https://github.com/login/oauth/authorize"]')
            ).to_have_attribute("href", re.compile("client_id=demo-github"))
            browser.close()

        self.assertFalse(Instance.objects.get().is_telemetry_enabled)
        self.assertEqual(Instance.objects.get().instance_name, "Northwind")
        self.assertEqual(get_email_configuration()[0], "127.0.0.1")

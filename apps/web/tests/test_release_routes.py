"""Load every file-backed route through the production static server in Chromium.

The anonymous API fixture isolates lazy chunk/routing failures. Authenticated
routes are additionally exercised against Django by test_release_contracts.
"""

import os
import re
import unittest
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ORIGIN = os.environ.get("PLANE_TEST_URL", "http://127.0.0.1:3300").rstrip("/")
APPS = Path(__file__).resolve().parents[2]


def anonymous(route):
    url = urlsplit(route.request.url)
    if url.netloc != urlsplit(ORIGIN).netloc:
        return route.abort()
    if not url.path.startswith("/api/"):
        return route.continue_()
    endpoints = {
        "/api/instances/": {
            "is_setup_done": True,
            "instance_name": "Preview",
            "is_signup_screen_visited": True,
        },
        "/api/configs/": {"email_password_login": True},
        "/api/auth/csrf/": {"csrf_token": "local-test", "user": None},
    }
    if url.path in endpoints:
        return route.fulfill(json=endpoints[url.path])
    return route.fulfill(status=401, json={"error": "Sign in"})


class ReleaseRouting(unittest.TestCase):
    def test_invitation_parameters_and_load_failure(self):
        requests = []

        def respond(route):
            path = urlsplit(route.request.url).path
            if path.endswith("/join/"):
                requests.append(path)
                if path == "/api/workspaces/alpha/invitations/current/join/":
                    return route.fulfill(
                        json={"accepted": False, "workspace": {"name": "Alpha"}}
                    )
                return route.fulfill(status=404, json={"detail": "Invalid invitation"})
            return anonymous(route)

        with sync_playwright() as runner:
            browser = runner.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
            page = browser.new_page()
            page.route("**/*", respond)
            page.set_default_timeout(8000)
            link = ORIGIN + "/workspace-invitations/?"
            for query in (
                "",
                "slug=alpha",
                "invitation_id=current",
                "slug=alpha&slug=beta&invitation_id=current",
            ):
                page.goto(link + query)
                page.get_by_text(
                    "This invitation link is not active anymore."
                ).wait_for()
            self.assertEqual(requests, [])
            page.goto(link + "slug=alpha&invitation_id=expired")
            page.get_by_text("This invitation link is not active anymore.").wait_for()
            self.assertIn("/api/workspaces/alpha/invitations/expired/join/", requests)
            page.goto(link + "slug=alpha&invitation_id=current")
            page.get_by_text("You have been invited to Alpha").wait_for()
            page.get_by_text("Accept", exact=True).wait_for()
            self.assertEqual(
                requests[-1], "/api/workspaces/alpha/invitations/current/join/"
            )
            browser.close()

    def test_all_lazy_routes_and_chunks(self):
        errors = []
        with sync_playwright() as runner:
            browser = runner.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
            page = browser.new_page()
            page.route("**/*", anonymous)
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.on(
                "response",
                lambda r: (
                    errors.append((r.status, r.url))
                    if r.request.resource_type in ("script", "stylesheet")
                    and r.url.startswith(ORIGIN + "/")
                    and r.status >= 400
                    else None
                ),
            )
            for app, base, count in (("web", "", 67), ("space", "/spaces", 7)):
                pages = APPS / app / "pages"
                files = sorted(pages.rglob("*.tsx"))
                self.assertEqual(len(files), count)
                if app == "web":
                    self.assertIn(pages / "[workspaceSlug]/r40-hub/index.tsx", files)
                for file in files:
                    label = "/" + file.relative_to(pages).with_suffix("").as_posix()
                    route = (
                        re.sub(r"\[\w+\]", "sample", label.removesuffix("/index"))
                        or "/"
                    )
                    with self.subTest(client=app, path=route):
                        response = page.goto(
                            ORIGIN + base + route, wait_until="domcontentloaded"
                        )
                        self.assertEqual(response.status, 200)
                        page.wait_for_function(
                            """() => {
                            const text = document.querySelector('#root')?.innerText.trim()
                            return text && text !== "Loading…" && text !== "Loading..."
                        }""",
                            timeout=12000,
                        )
                        text = page.locator("#root").inner_text()
                        self.assertNotIn("Exception Detected!", text)
                        self.assertNotIn("Unable to load this page.", text)
                for ext in ("js", "css"):
                    missing = page.request.get(
                        ORIGIN + base + "/assets/missing-release-chunk." + ext
                    )
                    self.assertEqual(missing.status, 404)
            redirect = page.request.get(ORIGIN + "/spaces?ref=release", max_redirects=0)
            self.assertEqual(redirect.status, 308)
            self.assertEqual(redirect.headers["location"], "/spaces/?ref=release")
            browser.close()
        self.assertEqual(errors, [])

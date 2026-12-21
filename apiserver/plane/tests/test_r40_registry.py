"""Workspace, PostgreSQL receipt and Redis dispatch integration tests."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
from types import SimpleNamespace

from django.core.exceptions import ImproperlyConfigured
from django.db import connections
from django.test import (
    Client,
    RequestFactory,
    SimpleTestCase,
    TransactionTestCase,
    override_settings,
)

from plane.core_auth.guard import AuthenticatedPrincipal
from plane.db.models import User, Workspace, WorkspaceMember
from plane.db.models.workspace import WorkspaceRole
from plane.r40_isolated.contract import IsolatedFeatureManifest
from plane.r40_isolated.dispatch import MAX_BYTES, FeatureError, endpoint, mutate
from plane.r40_isolated.models import IdempotencyKey
from plane.r40_isolated.registry import Plugin, discover
from plane.r40_isolated.registry import urlpatterns as feature_urls

SPEC = IsolatedFeatureManifest(
    "R40-F01",
    87,
    1,
    "workspace-title",
    "workspace_title_f01",
    "/api/v2/open_source_jira_plane/workspace-title",
    "/api/v2/r40/title",
    "tenancy",
)
PLUGIN = Plugin(SPEC, __name__, False, True, ("owner", "admin"))


def handle(*, principal, method, payload):
    workspaces = Workspace.objects
    if method == "POST":
        workspaces = workspaces.select_for_update()
    workspace = workspaces.get(pk=principal.tenant_id)
    if method == "POST":
        workspace.name += payload["suffix"]
        workspace.save(update_fields=["name"])
        if len(workspace.name) > 20:
            raise FeatureError("TITLE_TOO_LONG")
    return {"title": workspace.name}


urlpatterns = feature_urls([PLUGIN])


class RegistrationTests(SimpleTestCase):
    def test_inactive_manifests_and_role_visibility(self):
        module = SimpleNamespace(__name__="features.f01_title", MANIFEST=SPEC)
        plugins = discover([(module, False)])
        self.assertFalse(plugins[0].enabled)
        self.assertEqual(feature_urls(plugins), [])
        module.ENABLED = True
        module.ROLES = ("owner",)
        plugin = discover([(module, True)])[0]
        self.assertTrue(plugin.package)
        self.assertTrue(plugin.visible(SimpleNamespace(roles=("owner", "admin"))))
        self.assertFalse(plugin.visible(SimpleNamespace(roles=("member",))))
        with self.assertRaises(ImproperlyConfigured):
            replace(PLUGIN, module="plane.r40_isolated.contract").handler()

    def test_collisions_and_malformed_modules_fail_startup(self):
        module = SimpleNamespace(__name__="features.f01_title", MANIFEST=SPEC)
        with self.assertRaises(ImproperlyConfigured):
            discover([(module, False), (module, False)])
        for change in (
            {"MANIFEST": None},
            {"ROLES": ("guest",)},
            {"ENABLED": "false"},
            {"MANIFEST": replace(SPEC, alias_route="/admin/")},
            {"MANIFEST": replace(SPEC, issue_number=91)},
        ):
            with self.subTest(change=change), self.assertRaises(ImproperlyConfigured):
                discover([(SimpleNamespace(**(vars(module) | change)), False)])


@override_settings(ROOT_URLCONF=__name__)
class DispatchTests(TransactionTestCase):
    url = "/api/workspaces/realm/r40/workspace-title/"

    def setUp(self):
        self.user = User.objects.create(
            username="registry", email="registry@example.test"
        )
        self.workspace = Workspace.objects.create(
            name="Realm", slug="realm", owner=self.user
        )
        self.member = WorkspaceMember.objects.create(
            member=self.user, workspace=self.workspace, role=WorkspaceRole.ADMIN
        )
        self.client.force_login(self.user)
        self.principal = AuthenticatedPrincipal(
            str(self.workspace.pk),
            str(self.user.pk),
            ("owner", "admin"),
            "session",
            "realm",
        )

    def post(self, body, key="request-01"):
        return self.client.post(
            self.url, body, content_type="application/json", HTTP_IDEMPOTENCY_KEY=key
        )

    def test_route_alias_rbac_csrf_and_rate_limit(self):
        self.assertEqual(Client().get(self.url).status_code, 401)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.user)
        self.assertEqual(csrf.post(self.url).status_code, 403)
        for route in (self.url, SPEC.canonical_route, SPEC.alias_route):
            response = self.client.get(route)
            self.assertEqual(response.json(), {"title": "Realm"})
            self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(
            self.client.get(self.url.replace("realm", "other")).status_code, 403
        )
        self.assertEqual(self.client.delete(self.url).status_code, 405)
        self.member.role = WorkspaceRole.MEMBER
        self.member.save()
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_real_exhausted_bucket(self):
        from plane.r40_batch1.resilience import PerTenantTokenBucketLimiter

        slow = PerTenantTokenBucketLimiter(
            capacity=1, refill_per_second=0.01, namespace="isolated"
        )
        self.assertTrue(slow.allow(self.principal.tenant_id, SPEC.feature_id)[0])
        self.assertFalse(slow.allow(self.principal.tenant_id, SPEC.feature_id)[0])
        request = RequestFactory().get(self.url)
        request.user = self.user
        view = endpoint(PLUGIN, handle, rate_limiter=slow)
        self.assertEqual(view(request, slug="realm").status_code, 429)
        slow.reset(self.principal.tenant_id, SPEC.feature_id)

    def test_validation_and_transaction_rollback(self):
        self.assertEqual(self.client.post(self.url).status_code, 415)
        for body in ("{", "[]", '{"suffix":NaN}', b"\xff"):
            self.assertEqual(self.post(body).status_code, 400)
        self.assertEqual(self.post("a" * (MAX_BYTES + 1)).status_code, 413)
        for key in ("", "a" * 129, "a b"):
            self.assertEqual(self.post({}, key).status_code, 400)
        self.assertEqual(
            self.post({"suffix": "z" * 21}).json()["code"], "TITLE_TOO_LONG"
        )
        self.workspace.refresh_from_db()
        self.assertEqual(self.workspace.name, "Realm")
        self.assertEqual(IdempotencyKey.objects.count(), 0)
        self.assertEqual(self.post({"suffix": "!"}).json(), {"title": "Realm!"})

    def test_replay_is_actor_role_payload_and_workspace_bound(self):
        payload = {"suffix": "!"}
        self.assertEqual(self.post(payload).json(), self.post(payload).json())
        self.assertEqual(self.post({"suffix": "?"}).status_code, 409)
        for other in (
            replace(self.principal, actor_id="different"),
            replace(self.principal, roles=("admin",)),
        ):
            with self.assertRaises(FeatureError):
                mutate(SPEC.feature_id, handle, other, "request-01", payload)
        second = Workspace.objects.create(name="Second", slug="second", owner=self.user)
        WorkspaceMember.objects.create(
            member=self.user, workspace=second, role=WorkspaceRole.ADMIN
        )
        self.assertEqual(self.client.get(SPEC.alias_route).status_code, 403)
        self.assertEqual(
            self.client.get(SPEC.alias_route, {"workspace": "second"}).json(),
            {"title": "Second"},
        )
        self.assertEqual(
            self.client.post(
                self.url.replace("realm", "second"),
                payload,
                content_type="application/json",
                HTTP_IDEMPOTENCY_KEY="request-01",
            ).json(),
            {"title": "Second!"},
        )
        self.assertEqual(IdempotencyKey.objects.count(), 2)
        self.assertFalse(
            IdempotencyKey.objects.filter(idempotency_key="request-01").exists()
        )
        self.workspace.refresh_from_db()
        self.assertEqual(self.workspace.name, "Realm!")

    def test_simultaneous_writers_commit_one_mutation(self):
        barrier = Barrier(2)

        def write():
            try:
                barrier.wait(timeout=10)
                return mutate(
                    SPEC.feature_id, handle, self.principal, "parallel", {"suffix": "!"}
                )
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: write(), range(2)))
        self.assertEqual(results, [{"title": "Realm!"}] * 2)
        self.workspace.refresh_from_db()
        self.assertEqual(self.workspace.name, "Realm!")
        self.assertEqual(IdempotencyKey.objects.count(), 1)

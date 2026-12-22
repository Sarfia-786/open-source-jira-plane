"""HTTP and live membership regressions for the workspace hub."""

from django.test import RequestFactory, TestCase

from plane.core_auth.guard import (
    AuthError,
    enforce_auth_guard,
    issue_signed_bearer_token,
)
from plane.db.models import APIActivityLog, APIToken, User, Workspace, WorkspaceMember
from plane.db.models.workspace import WorkspaceRole
from plane.r40_isolated.registry import PLUGINS


class WorkspaceScopeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username="staff", email="staff@example.test")
        cls.other = User.objects.create(username="lead", email="lead@example.test")
        cls.a = Workspace.objects.create(name="First", slug="first", owner=cls.user)
        cls.b = Workspace.objects.create(name="Second", slug="second", owner=cls.other)
        WorkspaceMember.objects.create(
            member=cls.user, workspace=cls.a, role=WorkspaceRole.ADMIN
        )
        cls.member = WorkspaceMember.objects.create(
            member=cls.user, workspace=cls.b, role=WorkspaceRole.MEMBER
        )
        cls.url = "/api/workspaces/second/r40-hub/"

    def test_multi_workspace_session_and_personal_key_must_select_the_resource(self):
        key = APIToken.objects.create(user=self.user)
        session = RequestFactory().get(self.url)
        session.user = self.user
        api = RequestFactory().get(self.url, headers={"X-Api-Key": key.token})
        for request in (session, api):
            with self.subTest(request=request):
                scope = enforce_auth_guard(request, resource_tenant_id=str(self.b.pk))
                self.assertEqual(scope.primary_role, "member")
                with self.assertRaises(AuthError):
                    enforce_auth_guard(
                        request,
                        required_roles=("admin",),
                        resource_tenant_id=str(self.b.pk),
                    )
                with self.assertRaises(AuthError):
                    enforce_auth_guard(request)

    def test_anonymous_denied_and_member_can_read_only_the_requested_workspace(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.client.force_login(self.user)
        result = self.client.get(self.url)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(
            result.json(),
            {
                "workspace": "second",
                "role": "member",
                "features": [
                    {"id": plugin.manifest.feature_id, "slug": plugin.manifest.slug}
                    for plugin in PLUGINS
                    if plugin.enabled and "member" in plugin.roles
                ],
            },
        )
        self.assertIn("no-store", result["Cache-Control"])
        self.assertEqual(self.client.post(self.url).status_code, 405)
        self.assertEqual(
            self.client.get(self.url, HTTP_X_TENANT_ID=str(self.a.pk)).status_code, 403
        )
        self.assertEqual(
            self.client.get(self.url, HTTP_AUTHORIZATION="Bearer").status_code, 401
        )
        self.assertEqual(
            self.client.get("/api/workspaces/first/r40-hub/").json()["role"], "owner"
        )
        for role in (WorkspaceRole.GUEST, WorkspaceRole.VIEWER):
            self.member.role = role
            self.member.save()
            self.assertEqual(self.client.get(self.url).status_code, 403)
        self.member.is_active = False
        self.member.save()
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(
            self.client.get("/api/workspaces/unknown/r40-hub/").status_code, 403
        )

    def test_signed_role_cannot_outlive_demotion_or_revocation(self):
        bearer = issue_signed_bearer_token(
            tenant_id=str(self.b.pk), actor_id=str(self.user.pk), roles=["member"]
        )
        headers = {"Authorization": f"Bearer {bearer}"}
        self.assertEqual(self.client.get(self.url, headers=headers).status_code, 200)
        self.assertEqual(
            self.client.get(
                "/api/workspaces/first/r40-hub/", headers=headers
            ).status_code,
            403,
        )
        self.member.role = WorkspaceRole.VIEWER
        self.member.save()
        self.assertEqual(self.client.get(self.url, headers=headers).status_code, 403)
        self.member.delete()
        self.assertEqual(self.client.get(self.url, headers=headers).status_code, 401)

    def test_bound_key_never_hops_workspaces_or_enters_activity_log(self):
        key = APIToken.objects.create(user=self.user, workspace=self.b)
        headers = {"X-Api-Key": key.token}
        self.assertEqual(self.client.get(self.url, headers=headers).status_code, 200)
        self.assertEqual(
            self.client.get(
                "/api/workspaces/first/r40-hub/", headers=headers
            ).status_code,
            403,
        )
        self.user.is_active = False
        self.user.save()
        self.assertEqual(self.client.get(self.url, headers=headers).status_code, 401)
        self.assertFalse(APIActivityLog.objects.exists())

    def test_activity_metadata_excludes_secrets_even_on_unrelated_routes(self):
        key = APIToken.objects.create(user=self.user, workspace=self.b)
        response = self.client.get(
            "/api/configs/?reference=private",
            HTTP_X_API_KEY=key.token,
            HTTP_AUTHORIZATION="Bearer private",
            HTTP_USER_AGENT="private",
        )
        log = APIActivityLog.objects.get()
        self.assertNotEqual(log.token_identifier, key.token)
        self.assertEqual(len(log.token_identifier), 64)
        self.assertEqual(log.response_code, response.status_code)
        self.assertEqual(log.path, "api/configs/")
        for field in ("headers", "body", "response_body", "query_params", "user_agent"):
            self.assertIsNone(getattr(log, field))

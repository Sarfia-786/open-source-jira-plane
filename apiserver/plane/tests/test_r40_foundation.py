"""Exercise the shared R40 contracts in the coverage-gated Django suite."""

import json
import uuid
from datetime import datetime, timedelta

from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from plane.core_auth.guard import (
    AuthError,
    DjangoAuthResolver,
    enforce_auth_guard,
    issue_signed_bearer_token,
)
from plane.db.models import APIToken, User, Workspace, WorkspaceMember
from plane.db.models.workspace import WorkspaceRole
from plane.r40_batch1.engine import (
    PerTenantCircuitBreakerRegistry,
    PerTenantTokenBucketLimiter,
    build_cloud_event,
    compute_chained_checksum,
    compute_payload_hash,
    decrypt_aes_256_gcm,
    encrypt_aes_256_gcm,
    format_sse_frame,
    sign_hmac_sha256,
    validate_dag_kahn,
    verify_hmac_sha256,
)


@override_settings(SECRET_KEY="local-foundation-verification-key")
class FoundationAuthTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username="r40-member", email="r40@example.test")
        cls.workspace = Workspace.objects.create(
            name="Foundation", slug="foundation-test", owner=cls.user
        )
        cls.membership = WorkspaceMember.objects.create(
            workspace=cls.workspace, member=cls.user, role=WorkspaceRole.MEMBER
        )

    def test_api_key_uses_live_workspace_membership(self):
        token = APIToken.objects.create(user=self.user, workspace=self.workspace)
        request = RequestFactory().get("/", headers={"X-Api-Key": token.token})
        principal = enforce_auth_guard(
            request, resource_tenant_id=str(self.workspace.pk)
        )
        self.assertEqual(principal.auth_method, "api_key")
        self.assertEqual(principal.actor_id, str(self.user.pk))
        self.assertEqual(principal.workspace_slug, self.workspace.slug)
        self.assertEqual(principal.primary_role, "member")
        with self.assertRaises(AuthError) as cross_tenant:
            enforce_auth_guard(request, resource_tenant_id=str(uuid.uuid4()))
        self.assertEqual(cross_tenant.exception.code, "TENANT_MISMATCH")
        with self.assertRaises(AuthError) as denied:
            enforce_auth_guard(request, required_roles=("admin",))
        self.assertEqual(denied.exception.code, "FORBIDDEN_ROLE")
        WorkspaceMember.objects.filter(pk=self.membership.pk).update(is_active=False)
        with self.assertRaises(AuthError) as revoked:
            enforce_auth_guard(request)
        self.assertEqual(revoked.exception.code, "UNAUTHENTICATED")

    def test_expired_and_inactive_keys_are_not_accepted(self):
        for constraints in (
            {"is_active": False},
            {"expired_at": timezone.now() - timedelta(seconds=1)},
        ):
            with self.subTest(constraints=constraints):
                token = APIToken.objects.create(
                    user=self.user, workspace=self.workspace, **constraints
                )
                request = RequestFactory().get("/", headers={"X-Api-Key": token.token})
                with self.assertRaises(AuthError) as rejected:
                    enforce_auth_guard(request)
                response = rejected.exception.to_response()
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response["Cache-Control"], "no-store")
                self.assertEqual(
                    json.loads(response.content)["code"], "UNAUTHENTICATED"
                )

    def test_session_and_workspace_free_key_resolve_current_membership(self):
        token = APIToken.objects.create(user=self.user)
        api = RequestFactory().get("/", headers={"X-Api-Key": token.token})
        session = RequestFactory().get("/")
        session.user = self.user
        resolver = DjangoAuthResolver()
        for request, method in ((api, "api_key"), (session, "session")):
            with self.subTest(method=method):
                principal = resolver.resolve(request)
                self.assertEqual(principal.auth_method, method)
                self.assertEqual(principal.tenant_id, str(self.workspace.pk))
                self.assertEqual(principal.roles, ("member",))
        WorkspaceMember.objects.filter(pk=self.membership.pk).update(is_active=False)
        for request in (api, session):
            with self.assertRaises(AuthError):
                resolver.resolve(request)
        with self.assertRaises(AuthError):
            resolver.resolve(RequestFactory().get("/"))

    def test_server_issued_bearer_round_trip_and_expiry(self):
        claims = {
            "tenant_id": str(self.workspace.pk),
            "actor_id": str(self.user.pk),
            "roles": ["member"],
            "workspace_slug": self.workspace.slug,
        }
        for ttl in (60, -1):
            with self.subTest(ttl=ttl):
                token = issue_signed_bearer_token(**claims, ttl_seconds=ttl)
                request = RequestFactory().get(
                    "/", headers={"Authorization": f"Bearer {token}"}
                )
                if ttl > 0:
                    principal = enforce_auth_guard(
                        request, resource_tenant_id=claims["tenant_id"]
                    )
                    self.assertEqual(principal.auth_method, "bearer_hmac")
                    self.assertEqual(principal.workspace_slug, claims["workspace_slug"])
                    self.assertEqual(principal.actor_id, claims["actor_id"])
                else:
                    with self.assertRaisesMessage(
                        AuthError, "Bearer token has expired"
                    ):
                        enforce_auth_guard(request)


class FoundationWorkerTests(SimpleTestCase):
    def test_real_django_cache_connection_and_shared_resilience_state(self):
        namespace = f"foundation-ci:{uuid.uuid4().hex}"
        first = PerTenantTokenBucketLimiter(
            capacity=2, refill_per_second=0.001, namespace=namespace
        )
        second = PerTenantTokenBucketLimiter(
            capacity=2, refill_per_second=0.001, namespace=namespace
        )
        self.addCleanup(first.reset, "workspace", "feature")
        self.addCleanup(first.reset, "workspace", "other")
        self.assertEqual(first.allow("workspace", "feature"), (True, 1))
        self.assertEqual(second.allow("workspace", "feature"), (True, 0))
        self.assertEqual(second.allow("workspace", "feature"), (False, 0))
        self.assertEqual(second.allow("workspace", "other"), (True, 1))

        first_breaker = PerTenantCircuitBreakerRegistry(
            failure_threshold=2, namespace=namespace
        )
        second_breaker = PerTenantCircuitBreakerRegistry(
            failure_threshold=2, namespace=namespace
        )
        self.addCleanup(first_breaker.record_success, "workspace")
        self.assertFalse(first_breaker.record_failure("workspace"))
        self.assertTrue(second_breaker.record_failure("workspace"))
        self.assertTrue(first_breaker.is_open("workspace"))
        self.assertFalse(first_breaker.is_open("another-workspace"))
        second_breaker.record_success("workspace")
        self.assertEqual(first_breaker.status("workspace")["recent_failures"], 0)
        self.assertFalse(first_breaker.is_open("workspace"))
        with self.assertRaises(ValueError):
            first.allow("workspace", "feature", cost=3)
        with self.assertRaises(ValueError):
            second.allow("", "feature")

    def test_graph_accepts_dependencies_and_rejects_invalid_shapes(self):
        graph = [
            {"node_id": "z", "depends_on": ["a", "b"]},
            {"node_id": "b"},
            {"node_id": "a"},
        ]
        self.assertEqual(
            validate_dag_kahn(graph),
            {
                "execution_order": ["a", "b", "z"],
                "layers": [["a", "b"], ["z"]],
                "node_count": 3,
                "depth": 2,
            },
        )
        for nodes, limits, error in (
            ([], {}, "between 1 and"),
            (graph, {"max_nodes": 2}, "between 1 and"),
            (graph, {"max_depth": 1}, "depth exceeds"),
            ([{}], {}, "non-empty node_id"),
            ([{"node_id": "a"}, {"node_id": "a"}], {}, "Duplicate"),
            ([{"node_id": "a", "depends_on": ["a"]}], {}, "Self-loop"),
            ([{"node_id": "a", "depends_on": ["x"]}], {}, "unknown node"),
            (
                [
                    {"node_id": "a", "depends_on": ["b"]},
                    {"node_id": "b", "depends_on": ["a"]},
                ],
                {},
                "Cycle detected",
            ),
        ):
            with (
                self.subTest(nodes=nodes, limits=limits),
                self.assertRaisesMessage(ValueError, error),
            ):
                validate_dag_kahn(nodes, **limits)

    def test_cloud_event_serializes_as_a_single_sse_frame(self):
        data = {"tenant": "workspace", "status": "ready"}
        envelope = build_cloud_event(
            event_type="com.plane.foundation.ready.v1",
            source="/test",
            subject="workspace",
            data=data,
        )
        self.assertEqual(envelope["specversion"], "1.0")
        self.assertEqual(envelope["datacontenttype"], "application/json")
        self.assertIsNotNone(datetime.fromisoformat(envelope["time"]).utcoffset())
        event_id = envelope["id"]
        self.assertEqual(str(uuid.UUID(event_id)), event_id)
        frame = format_sse_frame("ready", envelope, event_id)
        id_line, event_line, data_line, *end = frame.split("\n")
        self.assertEqual(id_line, f"id: {event_id}")
        self.assertEqual(event_line, "event: ready")
        self.assertEqual(json.loads(data_line.removeprefix("data: ")), envelope)
        self.assertEqual(end, ["", ""])
        self.assertEqual(format_sse_frame("ready", {}), "event: ready\ndata: {}\n\n")

    def test_serialization_and_existing_crypto_adapters_round_trip(self):
        secret = "local-foundation-verification-key"
        payload_hash = compute_payload_hash({"b": 2, "a": 1})
        self.assertEqual(payload_hash, compute_payload_hash({"a": 1, "b": 2}))
        checksum_args = {
            "prev_checksum": "",
            "tenant_id": "workspace",
            "idempotency_key": "job",
            "status": "ready",
            "payload_hash": payload_hash,
        }
        self.assertNotEqual(
            compute_chained_checksum(**checksum_args, step_index=1),
            compute_chained_checksum(**checksum_args, step_index=2),
        )
        signature = sign_hmac_sha256(payload_hash, signing_secret=secret)
        self.assertTrue(
            verify_hmac_sha256(payload_hash.encode(), signature, signing_secret=secret)
        )
        for plaintext in ("foundation", b"foundation"):
            with self.subTest(plaintext=plaintext):
                envelope = encrypt_aes_256_gcm(
                    plaintext, aad=b"workspace", signing_secret=secret
                )
                self.assertEqual(envelope["alg"], "AES-256-GCM")
                self.assertEqual(
                    decrypt_aes_256_gcm(
                        envelope, aad=b"workspace", signing_secret=secret
                    ),
                    b"foundation",
                )

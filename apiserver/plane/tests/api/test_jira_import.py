import json
import socket
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import (
    APIClient,
    APIRequestFactory,
    force_authenticate,
)

from plane.app.serializers import ImporterSerializer
from plane.app.views.importer import ServiceIssueImportSummaryEndpoint
from plane.bgtasks.importer_task import service_importer
from plane.db.models import Importer, Project, User, Workspace, WorkspaceMember
from plane.utils.importers import jira


def dns_answer(ip):
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET
    return (family, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (ip, 443))


@override_settings(
    DEBUG=False, JIRA_IMPORT_ALLOWED_HOSTS={"jira.example.org:8443"}
)
class JiraSummaryTests(SimpleTestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.host = "company.atlassian.net"
        self.user = User(email="member@example.org", user_timezone="UTC")
        resolver = patch.object(jira.socket, "getaddrinfo")
        self.resolve = resolver.start()
        self.addCleanup(resolver.stop)
        self.resolve.return_value = [dns_answer("93.184.216.34")]
        transport = patch.object(jira.urllib3, "HTTPSConnectionPool")
        self.pool = transport.start()
        self.addCleanup(transport.stop)
        self.send = self.pool.return_value.__enter__.return_value.urlopen

    def summary(self, hostname):
        request = self.factory.get(
            "/",
            {
                "project_key": "test",
                "email": self.user.email,
                "api_token": "test-token",
                "cloud_hostname": hostname,
            },
        )
        force_authenticate(request, self.user)
        return ServiceIssueImportSummaryEndpoint.as_view()(
            request, slug="demo", service="jira"
        )

    def test_summary_preserves_results_and_pins_tls_connection(self):
        user = {"displayName": "Tester", "accountType": "atlassian"}
        for hostname, authority, tls_name, port in (
            (self.host, self.host, self.host, 443),
            (
                "https://JIRA.example.org:8443/",
                "jira.example.org:8443",
                "jira.example.org",
                8443,
            ),
        ):
            with self.subTest(hostname=hostname):
                self.resolve.reset_mock()
                self.send.reset_mock()
                self.send.side_effect = [
                    SimpleNamespace(status=200, data=json.dumps(body).encode())
                    for body in (
                        {"total": 5},
                        {"total": 2},
                        [{}],
                        {"total": 3},
                        [user, {"accountType": "app"}],
                    )
                ]
                response = self.summary(hostname)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    response.data,
                    {
                        "issues": 5,
                        "modules": 2,
                        "states": 1,
                        "labels": 3,
                        "users": [user],
                    },
                )
                self.resolve.assert_called_once_with(
                    tls_name, port, type=socket.SOCK_STREAM
                )
                args, options = self.pool.call_args
                self.assertEqual(args, ("93.184.216.34", port))
                self.assertEqual(options["server_hostname"], tls_name)
                self.assertEqual(options["assert_hostname"], tls_name)
                self.assertEqual(options["cert_reqs"], "CERT_REQUIRED")
                self.assertEqual(options["headers"]["Host"], authority)
                for call in self.send.call_args_list:
                    self.assertTrue(call.args[1].startswith("/rest/api/3/"))
                    self.assertIs(call.kwargs["redirect"], False)
                    self.assertIs(call.kwargs["retries"], False)

    def test_bad_authorities_rejected_before_dns(self):
        for host in (
            "http://" + self.host,
            self.host + "/path",
            self.host + "?query",
            "user@" + self.host,
            self.host + ".example.org",
            "jira.example.org",
            self.host + ":65536",
            "127.0.0.1",
            "[::1]",
            self.host + "\n",
        ):
            with self.subTest(host=host):
                self.assertEqual(self.summary(host).status_code, 400)
        self.resolve.assert_not_called()
        self.pool.assert_not_called()

    def test_all_dns_answers_must_be_public(self):
        for ip in (
            "10.0.0.1",
            "127.0.0.1",
            "169.254.169.254",
            "100.64.0.1",
            "::1",
            "fd00::1",
            "fe80::1",
            "::ffff:127.0.0.1",
            "ff02::1",
        ):
            with self.subTest(ip=ip):
                self.resolve.return_value = [
                    dns_answer("93.184.216.34"),
                    dns_answer(ip),
                ]
                self.assertEqual(self.summary(self.host).status_code, 400)
        self.pool.assert_not_called()

    def test_resolution_failure_rejected_before_connect(self):
        self.resolve.side_effect = socket.gaierror()
        self.assertEqual(self.summary(self.host).status_code, 400)
        self.pool.assert_not_called()

    def test_redirect_is_rejected_before_a_second_request(self):
        for code in (301, 302, 303, 307, 308):
            with self.subTest(code=code):
                self.send.reset_mock()
                self.send.return_value = SimpleNamespace(
                    status=code, headers={"Location": "/next"}
                )
                self.assertEqual(self.summary(self.host).status_code, 400)
                self.send.assert_called_once()

    def test_patch_validates_changed_metadata(self):
        importer = Importer(
            service="jira", metadata={"cloud_hostname": self.host}
        )
        self.resolve.return_value = [dns_answer("::1")]
        serializer = ImporterSerializer(
            importer,
            data={"metadata": {"cloud_hostname": self.host}},
            partial=True,
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("metadata", serializer.errors)

    def test_worker_rechecks_previously_queued_host(self):
        self.resolve.return_value = [dns_answer("10.0.0.1")]
        importer = Importer(
            service="jira", metadata={"cloud_hostname": self.host}
        )
        with patch.object(
            Importer.objects, "get", return_value=importer
        ), patch.object(importer, "save"), patch(
            "plane.bgtasks.importer_task.requests.post"
        ) as handoff:
            service_importer.run("jira", importer.id)
        self.assertEqual(importer.status, "failed")
        handoff.assert_not_called()


@override_settings(
    DEBUG=False,
    JIRA_IMPORT_ALLOWED_HOSTS={"jira.example.org:8443"},
    PROXY_BASE_URL="https://proxy.example.org",
)
class JiraImportQueueTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(
            email="admin@example.org", username="admin"
        )
        workspace = Workspace.objects.create(
            name="Demo", slug="demo", owner=self.user
        )
        WorkspaceMember.objects.create(
            workspace=workspace, member=self.user, role=20
        )
        self.project = Project.objects.create(
            name="Test", identifier="TEST", workspace=workspace
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def submit(self, metadata):
        return self.client.post(
            "/api/workspaces/demo/projects/importers/jira/",
            {
                "project_id": str(self.project.id),
                "metadata": metadata,
                "data": {"users": []},
                "config": {"epics_to_modules": True},
            },
            format="json",
        )

    @patch("plane.app.views.importer.service_importer.delay")
    @patch.object(
        jira.socket, "getaddrinfo", return_value=[dns_answer("10.0.0.1")]
    )
    def test_invalid_destination_never_creates_or_enqueues_import(
        self, resolve, enqueue
    ):
        for metadata in (
            None,
            [],
            {},
            {"cloud_hostname": "company.atlassian.net"},
        ):
            with self.subTest(metadata=metadata):
                self.assertEqual(self.submit(metadata).status_code, 400)
        self.assertFalse(Importer.objects.exists())
        enqueue.assert_not_called()

    @patch("plane.bgtasks.importer_task.requests.post")
    @patch("plane.app.views.importer.service_importer.delay")
    @patch.object(
        jira.socket, "getaddrinfo", return_value=[dns_answer("93.184.216.34")]
    )
    def test_approved_hosts_queue_and_reach_worker_handoff(
        self, resolve, enqueue, handoff
    ):
        for hostname in ("company.atlassian.net", "jira.example.org:8443"):
            with self.subTest(hostname=hostname):
                response = self.submit(
                    {"cloud_hostname": f"https://{hostname}/"}
                )
                self.assertEqual(response.status_code, 201, response.data)
                importer = Importer.objects.get(pk=response.data["id"])
                self.assertEqual(importer.metadata["cloud_hostname"], hostname)
                enqueue.assert_called_with("jira", importer.id)
                service_importer.run("jira", importer.id)
                body = json.loads(handoff.call_args.kwargs["json"])
                self.assertEqual(body["metadata"]["cloud_hostname"], hostname)
                self.assertEqual(body["status"], "processing")

import json
import socket
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit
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
from plane.db.models import (
    Importer,
    Issue,
    Project,
    State,
    User,
    Workspace,
    WorkspaceMember,
)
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
        for deployment, hostname, port in (
            ("Cloud", self.host, 443),
            ("Server", "jira.example.org", 8443),
            ("Data Center", "jira.example.org", 8443),
        ):
            with self.subTest(deployment=deployment):
                cloud = deployment == "Cloud"
                user = (
                    {
                        "displayName": "Tester",
                        "accountId": "a",
                        "accountType": "atlassian",
                    }
                    if cloud
                    else {"displayName": "Tester", "key": "tester"}
                )
                authority = hostname if cloud else f"{hostname}:{port}"
                requests = []

                def reply(method, target, **options):
                    path, query = urlsplit(target).path, parse_qs(
                        urlsplit(target).query
                    )
                    self.assertEqual(method, "GET")
                    self.assertEqual(
                        options, {"redirect": False, "retries": False}
                    )
                    requests.append(path)
                    if path == "/rest/api/2/serverInfo":
                        data = {"deploymentType": deployment}
                    elif path == (
                        "/rest/api/3/search/jql"
                        if cloud
                        else "/rest/api/2/search"
                    ):
                        self.assertEqual(
                            query["jql"], ["project=TEST ORDER BY key"]
                        )
                        first = (
                            "nextPageToken" not in query
                            if cloud
                            else query["startAt"] == ["0"]
                        )
                        data = {
                            "issues": [
                                {
                                    "fields": {
                                        "issuetype": {
                                            "name": "Epic" if first else "Task"
                                        },
                                        "labels": ["shared"],
                                    }
                                }
                            ]
                        }
                        if cloud:
                            data.update(
                                {"nextPageToken": "page2", "isLast": False}
                                if first
                                else {"isLast": True}
                            )
                            if not first:
                                self.assertEqual(
                                    query["nextPageToken"], ["page2"]
                                )
                        else:
                            data.update(
                                {"startAt": 0 if first else 1, "total": 2}
                            )
                            self.assertEqual(
                                query["startAt"], [str(data["startAt"])]
                            )
                    elif path == "/rest/api/2/project/TEST/statuses":
                        data = [
                            {"statuses": [{"id": "1"}]},
                            {"statuses": [{"id": "1"}, {"id": "2"}]},
                        ]
                    elif path == (
                        "/rest/api/3/users/search"
                        if cloud
                        else "/rest/api/2/user/assignable/multiProjectSearch"
                    ):
                        if not cloud:
                            self.assertEqual(query["projectKeys"], ["TEST"])
                        data = (
                            [user, {"accountId": "x", "accountType": "app"}]
                            if cloud
                            else [user]
                        )
                    else:
                        self.fail(f"Unexpected Jira endpoint {path}")
                    return SimpleNamespace(
                        status=200, data=json.dumps(data).encode()
                    )

                self.send.side_effect = reply
                self.resolve.reset_mock()
                response = self.summary("https://" + authority)
                self.assertEqual(response.status_code, 200, response.data)
                self.assertEqual(
                    response.data,
                    {
                        "issues": 1,
                        "modules": 1,
                        "labels": 1,
                        "states": 2,
                        "users": [user],
                    },
                )
                self.assertEqual(len(requests), 5)
                self.resolve.assert_called_once_with(
                    hostname, port, type=socket.SOCK_STREAM
                )
                args, options = self.pool.call_args
                self.assertEqual(args, ("93.184.216.34", port))
                self.assertEqual(options["server_hostname"], hostname)
                self.assertEqual(options["assert_hostname"], hostname)
                self.assertEqual(options["cert_reqs"], "CERT_REQUIRED")
                self.assertEqual(options["headers"]["Host"], authority)

    def test_redirect_during_pagination_returns_400(self):
        self.send.side_effect = [
            SimpleNamespace(status=200, data=b'{"deploymentType":"Cloud"}'),
            SimpleNamespace(
                status=200,
                data=b'{"issues": [], "isLast": false, "nextPageToken":"cursor"}',
            ),
            SimpleNamespace(status=302, headers={"Location": "/other"}),
        ]
        self.assertEqual(self.summary(self.host).status_code, 400)
        self.assertEqual(self.send.call_count, 3)
        self.assertTrue(
            all(
                call.kwargs["redirect"] is False
                for call in self.send.call_args_list
            )
        )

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

    def submit(self, metadata, users=None):
        return self.client.post(
            "/api/workspaces/demo/projects/importers/jira/",
            {
                "project_id": str(self.project.id),
                "metadata": metadata,
                "data": {"users": users or []},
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
        handoff.return_value.status_code = 202
        State.objects.create(
            project=self.project, name="Open", color="#333333", default=True
        )
        for hostname in ("company.atlassian.net", "jira.example.org:8443"):
            with self.subTest(hostname=hostname):
                response = self.submit(
                    {"cloud_hostname": f"https://{hostname}/"},
                    [
                        {"email": self.user.email, "import": "invite"},
                        {"email": "new@example.org", "import": "invite"},
                    ],
                )
                self.assertEqual(response.status_code, 201, response.data)
                importer = Importer.objects.get(pk=response.data["id"])
                self.assertEqual(importer.metadata["cloud_hostname"], hostname)
                enqueue.assert_called_with("jira", importer.id)
                service_importer.run("jira", importer.id)
                self.assertIs(
                    handoff.call_args.kwargs["allow_redirects"], False
                )
                body = json.loads(handoff.call_args.kwargs["json"])
                self.assertEqual(body["metadata"]["cloud_hostname"], hostname)
                self.assertEqual(body["status"], "processing")
                self.assertEqual(
                    User.objects.get(
                        email="new@example.org"
                    ).notification_preferences.count(),
                    1,
                )
                # Exercise the repository's two receiving endpoints with the
                # payloads that the separately deployed importer sends back.
                root = f"/api/workspaces/demo/projects/{self.project.id}"
                created = self.client.post(
                    f"{root}/bulk-import-issues/jira/",
                    {"issues_data": [{"name": f"Imported from {hostname}"}]},
                    format="json",
                )
                self.assertEqual(created.status_code, 201, created.data)
                self.assertTrue(
                    Issue.issue_objects.filter(
                        project=self.project, name=f"Imported from {hostname}"
                    ).exists()
                )
                completed = self.client.post(
                    f"{root}/service/jira/importers/{importer.id}/",
                    {"status": "completed"},
                    format="json",
                )
                self.assertEqual(completed.status_code, 200)
                importer.refresh_from_db()
                self.assertEqual(importer.status, "completed")

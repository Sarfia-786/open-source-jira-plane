import socket
from unittest.mock import patch

from plane.db.models import Importer
from .base import IntegrationAPITestCase


class JiraImporterContractTests(IntegrationAPITestCase):
    def setUp(self):
        super().setUp()
        self.summary_url = f"{self.workspace_url}/importers/jira/"
        self.submit_url = f"{self.workspace_url}/projects/importers/jira/"
        self.metadata = {
            "email": "importer@example.org",
            "api_token": "test-token",
            "project_key": "APP",
            "cloud_hostname": "team.atlassian.net",
        }

    @patch("plane.app.views.importer.jira_project_issue_summary")
    def test_wizard_summary_contract_and_error_mapping(self, summary):
        payload = {
            "issues": 12,
            "modules": 2,
            "states": 3,
            "labels": 1,
            "users": [
                {"displayName": "Ada", "emailAddress": "ada@example.org"}
            ],
        }
        summary.return_value = payload
        response = self.client.get(self.summary_url, self.metadata)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), payload)
        summary.assert_called_once_with(
            self.metadata["email"],
            self.metadata["api_token"],
            "APP",
            "team.atlassian.net",
        )
        summary.return_value = {"error": "Jira rejected the request."}
        response = self.client.get(self.summary_url, self.metadata)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), summary.return_value)

    def test_invalid_project_key_and_missing_credentials_return_400(self):
        for missing in self.metadata:
            with self.subTest(missing=missing):
                incomplete = self.metadata.copy()
                del incomplete[missing]
                self.assertEqual(
                    self.client.get(self.summary_url, incomplete).status_code,
                    400,
                )
        invalid = {**self.metadata, "project_key": "spaces are invalid"}
        self.assertEqual(
            self.client.get(self.summary_url, invalid).status_code, 400
        )

    @patch(
        "socket.getaddrinfo",
        return_value=[
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))
        ],
    )
    @patch("plane.app.views.importer.service_importer.delay")
    def test_valid_import_persists_payload_and_enqueues_exact_job(
        self, enqueue, resolve
    ):
        data = {"users": [], "total_issues": 2}
        config = {"epics_to_modules": True}
        response = self.client.post(
            self.submit_url,
            {
                "project_id": str(self.project.pk),
                "metadata": self.metadata,
                "data": data,
                "config": config,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        job = Importer.objects.get(pk=response.data["id"])
        self.assertEqual(
            (job.workspace, job.project, job.initiated_by),
            (self.workspace, self.project, self.admin),
        )
        self.assertEqual(job.status, "queued")
        self.assertEqual(
            (job.metadata, job.data, job.config), (self.metadata, data, config)
        )
        enqueue.assert_called_once_with("jira", job.pk)

    @patch("plane.app.views.importer.service_importer.delay")
    def test_rejected_import_does_not_enqueue(self, enqueue):
        response = self.client.post(
            self.submit_url,
            {
                "project_id": str(self.project.pk),
                "metadata": {
                    **self.metadata,
                    "cloud_hostname": "unapproved.example.org",
                },
                "data": {"users": []},
                "config": {},
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(
            Importer.objects.filter(project=self.project).exists()
        )
        enqueue.assert_not_called()

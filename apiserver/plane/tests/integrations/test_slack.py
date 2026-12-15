import os
from unittest.mock import patch

from plane.db.models import (
    ProjectMember,
    SlackProjectSync,
    WorkspaceIntegration,
)
from .base import IntegrationAPITestCase


@patch.dict(
    os.environ,
    {
        "SLACK_OAUTH_URL": "https://slack.com/api/oauth.v2.access",
        "SLACK_CLIENT_ID": "test-client",
        "SLACK_CLIENT_SECRET": "test-secret",
    },
)
class SlackIntegrationTests(IntegrationAPITestCase):
    def setUp(self):
        super().setUp()
        self.register("slack")
        self.url = f"{self.install_url}/slack/"

    @patch("plane.utils.integrations.slack.requests.post")
    def test_oauth_installs_workspace_and_project_sync(self, exchange):
        payload = {
            "ok": True,
            "access_token": "test-token",
            "scope": "incoming-webhook",
            "bot_user_id": "B1",
            "team": {"id": "T1", "name": "Engineering"},
            "incoming_webhook": {"url": "https://example.org/test-hook"},
        }
        exchange.return_value.json.return_value = payload
        response = self.client.post(
            self.url, {"code": "workspace-code"}, format="json"
        )
        self.assertEqual(response.status_code, 201, response.data)
        workspace_sync = WorkspaceIntegration.objects.get(
            pk=response.data["id"]
        )
        self.assertEqual(workspace_sync.config["team_id"], "T1")
        self.assertEqual(workspace_sync.workspace, self.workspace)
        self.assertTrue(workspace_sync.actor.is_bot)

        url = f"{self.project_url}/workspace-integrations/{workspace_sync.pk}/project-slack-sync/"
        # Workspace administration alone must not grant project access.
        self.assertEqual(
            self.client.post(url, {}, format="json").status_code, 403
        )
        ProjectMember.objects.create(
            project=self.project, member=self.admin, role=20
        )
        project_response = self.client.post(
            url, {"code": "project-code"}, format="json"
        )
        self.assertEqual(
            project_response.status_code, 200, project_response.data
        )
        sync = SlackProjectSync.objects.get(pk=project_response.data["id"])
        self.assertEqual(sync.project, self.project)
        self.assertEqual(sync.workspace_integration, workspace_sync)
        self.assertEqual(sync.webhook_url, payload["incoming_webhook"]["url"])
        self.assertTrue(
            ProjectMember.objects.filter(
                project=self.project, member=workspace_sync.actor
            ).exists()
        )
        self.assertEqual(exchange.call_count, 2)
        for request, code in zip(
            exchange.call_args_list, ("workspace-code", "project-code")
        ):
            self.assertEqual(
                request.args, ("https://slack.com/api/oauth.v2.access",)
            )
            self.assertEqual(
                request.kwargs["data"],
                {
                    "code": code,
                    "client_id": "test-client",
                    "client_secret": "test-secret",
                },
            )

    @patch("plane.utils.integrations.slack.requests.post")
    def test_missing_code_and_rejected_grant_do_not_install(self, exchange):
        self.assertEqual(
            self.client.post(self.url, {}, format="json").status_code, 400
        )
        exchange.assert_not_called()
        exchange.return_value.json.return_value = {
            "ok": False,
            "error": "invalid_code",
        }
        response = self.client.post(
            self.url, {"code": "expired"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(
            WorkspaceIntegration.objects.filter(
                workspace=self.workspace
            ).exists()
        )

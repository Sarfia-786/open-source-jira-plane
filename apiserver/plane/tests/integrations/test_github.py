from unittest.mock import Mock, patch

from plane.db.models import (
    GithubRepositorySync,
    User,
    ProjectMember,
    WorkspaceIntegration,
)
from .base import IntegrationAPITestCase


class GithubIntegrationTests(IntegrationAPITestCase):
    def setUp(self):
        super().setUp()
        self.register("github")
        self.url = f"{self.install_url}/github/"
        self.token_url = (
            "https://api.github.com/app/installations/7/access_tokens"
        )
        self.repositories_url = (
            "https://api.github.com/installation/repositories"
        )
        self.metadata = {
            "id": 7,
            "access_tokens_url": self.token_url,
            "repositories_url": self.repositories_url,
        }

    @patch(
        "plane.utils.integrations.github.get_jwt_token",
        return_value="app-token",
    )
    @patch("plane.utils.integrations.github.requests.post")
    @patch("plane.utils.integrations.github.requests.get")
    def test_install_list_second_page_and_bind_repository(
        self, get, post, jwt
    ):
        repositories = {
            "total_count": 101,
            "repositories": [{"id": 101, "name": "mobile"}],
        }
        get.side_effect = [
            Mock(json=lambda: self.metadata),
            Mock(json=lambda: repositories),
        ]
        post.return_value.json.return_value = {"token": "installation-token"}
        installed = self.client.post(
            self.url, {"installation_id": 7}, format="json"
        )
        self.assertEqual(installed.status_code, 201, installed.data)
        installation = WorkspaceIntegration.objects.get(
            pk=installed.data["id"]
        )
        self.assertEqual(installation.metadata, self.metadata)
        app_headers = {
            "Authorization": "Bearer app-token",
            "Accept": "application/vnd.github+json",
        }
        self.assertEqual(
            get.call_args_list[0].args,
            ("https://api.github.com/app/installations/7",),
        )
        self.assertEqual(get.call_args_list[0].kwargs["headers"], app_headers)

        listed = self.client.get(
            f"{self.install_url}/{installation.pk}/github-repositories/",
            {"page": 2},
        )
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json(), repositories)
        post.assert_called_once_with(self.token_url, headers=app_headers)
        self.assertEqual(
            get.call_args.args,
            (self.repositories_url + "?per_page=100&page=2",),
        )
        self.assertEqual(
            get.call_args.kwargs["headers"]["Authorization"],
            "Bearer installation-token",
        )

        sync_url = f"{self.project_url}/workspace-integrations/{installation.pk}/github-repository-sync/"
        # Workspace administration alone must not grant project access.
        self.assertEqual(
            self.client.post(sync_url, {}, format="json").status_code, 403
        )
        ProjectMember.objects.create(
            project=self.project, member=self.admin, role=20
        )
        for number, name in [(101, "mobile"), (102, "desktop")]:
            saved = self.client.post(
                sync_url,
                {
                    "name": name,
                    "owner": "example",
                    "url": f"https://github.com/example/{name}",
                    "repository_id": number,
                },
                format="json",
            )
            self.assertEqual(saved.status_code, 201, saved.data)
            self.assertEqual(
                saved.data["repo_detail"]["repository_id"], number
            )
        sync = GithubRepositorySync.objects.get(project=self.project)
        self.assertEqual(sync.repository.name, "desktop")
        self.assertEqual(sync.label.name, "GitHub")
        self.assertEqual(sync.actor, installation.actor)
        self.assertTrue(
            ProjectMember.objects.filter(
                project=self.project, member=installation.actor
            ).exists()
        )

    @patch("plane.utils.integrations.github.requests.get")
    def test_missing_installation_id_does_not_contact_github(self, get):
        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.data)
        self.assertFalse(
            WorkspaceIntegration.objects.filter(
                workspace=self.workspace
            ).exists()
        )
        get.assert_not_called()

    @patch("plane.utils.integrations.github.requests.get")
    def test_outsider_cannot_install(self, get):

        outsider = User.objects.create(
            username="visitor", email="visitor@example.org"
        )
        self.client.force_authenticate(outsider)
        self.assertEqual(
            self.client.post(
                self.url, {"installation_id": 7}, format="json"
            ).status_code,
            403,
        )
        get.assert_not_called()

    @patch(
        "plane.utils.integrations.github.get_jwt_token",
        return_value="app-token",
    )
    @patch("plane.utils.integrations.github.requests.post")
    @patch("plane.utils.integrations.github.requests.get")
    def test_import_summary_uses_installation_credentials_and_counts_paginated_labels(
        self, get, post, jwt
    ):
        repo = "https://api.github.com/repos/example/mobile"
        last_page = repo + "/labels?per_page=100&page=2"
        collaborators = [{"login": "ada", "id": 5}]
        get.side_effect = [
            Mock(json=lambda: self.metadata),
            Mock(json=lambda: {"open_issues_count": 9}),
            Mock(links={"last": {"url": last_page}}),
            Mock(json=lambda: [{"name": "last label"}]),
            Mock(json=lambda: collaborators),
        ]
        post.return_value.json.return_value = {"token": "installation-token"}
        installed = self.client.post(
            self.url, {"installation_id": 7}, format="json"
        )
        self.assertEqual(installed.status_code, 201)
        response = self.client.get(
            f"{self.workspace_url}/importers/github/",
            {"owner": "example", "repo": "mobile"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"issue_count": 9, "labels": 101, "collaborators": collaborators},
        )
        self.assertEqual(
            [call.args[0] for call in get.call_args_list[1:]],
            [
                repo,
                repo + "/labels?per_page=100&page=1",
                last_page,
                repo + "/collaborators?per_page=100&page=1",
            ],
        )
        for call in get.call_args_list[1:]:
            self.assertEqual(
                call.kwargs["headers"]["Authorization"],
                "Bearer installation-token",
            )

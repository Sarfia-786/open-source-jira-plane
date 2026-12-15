from rest_framework.test import APITestCase

from plane.db.models import (
    Integration,
    Project,
    User,
    Workspace,
    WorkspaceMember,
)


class IntegrationAPITestCase(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create(
            username="admin", email="admin@example.org"
        )
        cls.workspace = Workspace.objects.create(
            name="Demo", slug="demo", owner=cls.admin
        )
        WorkspaceMember.objects.create(
            workspace=cls.workspace, member=cls.admin, role=20
        )
        cls.project = Project.objects.create(
            name="App", identifier="APP", workspace=cls.workspace
        )
        cls.workspace_url = "/api/workspaces/demo"
        cls.install_url = f"{cls.workspace_url}/workspace-integrations"
        cls.project_url = f"{cls.workspace_url}/projects/{cls.project.pk}"

    def setUp(self):
        self.client.force_authenticate(self.admin)

    def register(self, provider):
        Integration.objects.get_or_create(
            provider=provider, defaults={"title": provider.title()}
        )

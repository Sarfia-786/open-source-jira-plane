from plane.db.models import (
    Project,
    ProjectMember,
    ProjectMemberInvite,
    User,
    Workspace,
    WorkspaceMember,
    WorkspaceMemberInvite,
)
from plane.license.models import InstanceConfiguration
from .test_sessions import BrowserTests, bootstrap, browser


class WorkspaceAccessTests(BrowserTests):
    url = "/api/workspaces/orbit/"

    def setUp(self):
        super().setUp()
        self.owner = User.objects.create(
            email="owner@example.com", username="owner"
        )
        self.workspace = Workspace.objects.create(
            name="Orbit", slug="orbit", owner=self.owner
        )
        self.owner_member = WorkspaceMember.objects.create(
            workspace=self.workspace, member=self.owner, role=20
        )
        self.member = WorkspaceMember.objects.create(
            workspace=self.workspace, member=self.user, role=5
        )
        self.login()

    def test_roles_are_checked_on_every_request(self):
        for role in [5, 10, 15, 20]:
            with self.subTest(role=role):
                self.member.role = role
                self.member.save()
                self.assertEqual(self.client.get(self.url).status_code, 200)
                self.assertEqual(
                    self.client.get(self.url + "invitations/").status_code,
                    200 if role == 20 else 403,
                )
                response = self.client.patch(
                    self.url, {"name": "Edited"}, format="json"
                )
                self.assertEqual(
                    response.status_code,
                    200 if role == 20 else 403,
                    response.data,
                )
                self.assertEqual(self.client.delete(self.url).status_code, 403)
        self.member.is_active = False
        self.member.save()
        for suffix in (
            "",
            "members/",
            "invitations/",
            "workspace-members/me/",
        ):
            self.assertEqual(
                self.client.get(self.url + suffix).status_code, 403
            )
        self.assertEqual(
            self.client.patch(self.url, {"name": "Removed"}).status_code, 403
        )
        self.workspace.refresh_from_db()
        self.assertEqual(self.workspace.name, "Edited")
        self.client.force_login(self.owner)
        self.client.credentials(HTTP_X_CSRFTOKEN=bootstrap(self.client))
        self.assertEqual(self.client.delete(self.url).status_code, 204)

    def test_members_cannot_escalate_and_admin_cannot_remove_owner(self):
        url = self.url + "members/"
        target = url + str(self.member.id) + "/"
        self.assertEqual(
            self.client.patch(target, {"role": 20}).status_code, 403
        )
        self.member.role = 20
        self.member.save()
        owner = url + str(self.owner_member.id) + "/"
        self.assertEqual(
            self.client.patch(owner, {"role": 5}).status_code, 400
        )
        self.assertEqual(self.client.delete(owner).status_code, 400)
        self.assertEqual(
            self.client.patch(target, {"role": 5}).status_code, 400
        )
        third = User.objects.create(
            email="third@example.com", username="third"
        )
        other = WorkspaceMember.objects.create(
            workspace=self.workspace, member=third, role=5
        )
        path = url + str(other.pk) + "/"
        self.assertEqual(
            self.client.patch(path, {"role": "not-a-role"}).status_code, 400
        )
        response = self.client.patch(
            path, {"role": 15, "is_active": False}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)
        other.refresh_from_db()
        self.assertEqual(other.role, 15)
        self.assertTrue(other.is_active)
        data = {"emails": [{"email": "guest@example.com", "role": 99}]}
        self.assertEqual(
            self.client.post(
                self.url + "invitations/", data, format="json"
            ).status_code,
            400,
        )
        self.assertFalse(WorkspaceMemberInvite.objects.exists())

    def test_project_grants_cannot_bypass_workspace_role_or_cross_projects(
        self,
    ):
        first = Project.objects.create(
            name="First", identifier="ONE", workspace=self.workspace
        )
        second = Project.objects.create(
            name="Second", identifier="TWO", workspace=self.workspace
        )
        grant = ProjectMember.objects.create(
            project=first, member=self.user, role=20
        )
        path = self.url + f"projects/{first.id}/issue-labels/"
        self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(
            self.client.post(path, {"name": "Denied"}).status_code, 403
        )
        self.member.role = 15
        self.member.save()
        self.assertEqual(
            self.client.get(
                path.replace(str(first.id), str(second.id))
            ).status_code,
            403,
        )
        result = self.client.post(path, {"name": "Priority", "color": "#f00"})
        self.assertEqual(result.status_code, 201, result.data)
        grant.role = 15
        grant.save()
        self.assertEqual(
            self.client.post(
                self.url + f"projects/{first.id}/members/", {}
            ).status_code,
            403,
        )
        self.member.is_active = False
        self.member.save()
        self.assertEqual(self.client.get(path).status_code, 403)

    def test_invitation_is_bound_to_email_and_browser_before_password_signup(
        self,
    ):
        InstanceConfiguration.objects.filter(key="ENABLE_SIGNUP").update(
            value="0"
        )
        email = "invited@example.com"
        invite = WorkspaceMemberInvite.objects.create(
            workspace=self.workspace, email=email, role=20
        )
        url = self.url + f"invitations/{invite.pk}/join/"
        data = {"email": email, "accepted": True}
        newcomer = browser()
        self.assertEqual(
            newcomer.post(url, data, format="json").status_code, 403
        )
        newcomer.credentials(HTTP_X_CSRFTOKEN=bootstrap(newcomer))
        self.assertEqual(
            newcomer.post(
                url, {**data, "email": self.user.email}, format="json"
            ).status_code,
            403,
        )
        self.assertEqual(
            newcomer.post(url, data, format="json").status_code, 200
        )
        payload = {"email": email, "password": self.password}
        self.assertEqual(
            self.client.post("/api/sign-up/", payload).status_code, 403
        )
        self.assertFalse(User.objects.filter(email=email).exists())
        result = newcomer.post("/api/sign-up/", payload)
        self.assertEqual(result.status_code, 200, result.data)
        grant = WorkspaceMember.objects.get(
            workspace=self.workspace, member__email=email
        )
        self.assertTrue(grant.member.is_email_verified)
        self.assertEqual(grant.role, 20)
        self.assertFalse(
            WorkspaceMemberInvite.objects.filter(pk=invite.pk).exists()
        )

    def test_private_project_cannot_be_joined_by_id_or_upgrade_workspace_access(
        self,
    ):
        project = Project.objects.create(
            name="Private",
            identifier="PRI",
            network=0,
            workspace=self.workspace,
        )
        invite = ProjectMemberInvite.objects.create(
            project=project, email=self.user.email, role=20
        )
        inbox = "/api/users/me/workspaces/orbit/projects/invitations/"
        self.assertNotIn(
            str(invite.pk), self.client.get(inbox).content.decode()
        )
        data = {"project_ids": [str(project.pk)]}
        self.assertEqual(
            self.client.post(inbox, data, format="json").status_code, 403
        )
        url = self.url + f"projects/{project.pk}/join/{invite.pk}/"
        response = self.client.post(
            url, {"email": self.user.email, "accepted": True}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.member.refresh_from_db()
        self.assertEqual(self.member.role, 5)
        self.assertEqual(
            self.client.post(
                self.url + f"projects/{project.pk}/issue-labels/", {}
            ).status_code,
            403,
        )
        self.assertFalse(
            ProjectMemberInvite.objects.filter(pk=invite.pk).exists()
        )

    def test_public_project_join_never_restores_old_admin_grant(self):
        project = Project.objects.create(
            name="Public",
            identifier="PUB",
            network=2,
            workspace=self.workspace,
        )
        grant = ProjectMember.objects.create(
            project=project, member=self.user, role=20, is_active=False
        )
        path = "/api/users/me/workspaces/orbit/projects/invitations/"
        result = self.client.post(
            path, {"project_ids": [str(project.pk)]}, format="json"
        )
        self.assertEqual(result.status_code, 201, result.data)
        grant.refresh_from_db()
        self.assertTrue(grant.is_active)
        self.assertEqual(grant.role, 5)

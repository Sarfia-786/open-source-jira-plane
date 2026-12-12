"""PostgreSQL regressions for Intake isolation and explicit acceptance."""
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from plane.db.models import (
    Cycle, CycleIssue, Inbox, InboxIssue, Issue, Module, ModuleIssue, Project,
    ProjectDeployBoard, ProjectMember, State, User, Workspace, WorkspaceMember,
)


@override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}})
class IntakeTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(email="member@example.com")
        cls.workspace = Workspace.objects.create(name="Test", slug="test", owner=cls.user)
        WorkspaceMember.objects.create(workspace=cls.workspace, member=cls.user, role=20)
        cls.project = Project.objects.create(
            name="Test", identifier="TEST", workspace=cls.workspace, inbox_view=True
        )
        ProjectMember.objects.create(project=cls.project, member=cls.user, role=15)
        cls.ready = State.objects.create(
            project=cls.project, name="Todo", group="unstarted", default=True, color="#000000"
        )
        cls.inbox = Inbox.objects.create(project=cls.project, name="Requests", is_default=True)
        cls.cycle = Cycle.objects.create(project=cls.project, name="Sprint", owned_by=cls.user)
        cls.path = f"/api/workspaces/test/projects/{cls.project.pk}/"
        cls.intake = cls.path + f"inboxes/{cls.inbox.pk}/inbox-issues/"
        cls.sprint = cls.path + f"cycles/{cls.cycle.pk}/cycle-issues/"
        cls.v1 = cls.path.replace("/api/", "/api/v1/")
        cls.public = f"/api/public/workspaces/test/project-boards/{cls.project.pk}/inboxes/{cls.inbox.pk}/inbox-issues/"

    def setUp(self):
        self.client.force_authenticate(self.user)
        for task in ("plane.bgtasks.issue_activites_task.issue_activity", "plane.bgtasks.webhook_task.send_webhook"):
            mock = patch(task + ".delay")
            mock.start()
            self.addCleanup(mock.stop)

    def submit(self, path=None):
        response = self.client.post(
            path or self.intake + "?expand=issue_inbox",
            {"issue": {"name": "Please fix this", "state_id": str(self.ready.pk)}, "status": 1},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content[:500])
        entry = InboxIssue.objects.get()
        self.assertEqual(entry.status, -2)
        self.assertEqual(entry.issue.state.name, "Triage")
        return entry

    def decide(self, entry, data, expected=200, versioned=False):
        url = self.v1 + "inbox-issues/" if versioned else self.intake
        response = self.client.patch(
            f"{url}{entry.issue_id}/?expand=issue_inbox" if not versioned else f"{url}{entry.issue_id}/",
            data, format="json"
        )
        self.assertEqual(response.status_code, expected, response.content[:500])
        entry.refresh_from_db()
        return response.json()

    def ids(self, url):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.content[:500])
        return {row["id"] for row in response.json()}

    def test_status_controls_board_and_legacy_cycle_membership(self):
        entry = self.submit()
        ordinary = Issue.objects.create(project=self.project, name="Already on board")
        CycleIssue.objects.create(project=self.project, cycle=self.cycle, issue=entry.issue)
        issue_id = str(entry.issue_id)
        for decision in (
            {"status": -2},
            {"status": 0, "snoozed_till": (timezone.now()+timedelta(days=2)).isoformat()},
            {"status": -1},
            {"status": 2, "duplicate_to": str(ordinary.pk)},
        ):
            with self.subTest(status=decision["status"]):
                self.decide(entry, decision)
                self.assertEqual(entry.issue.state.name, "Triage")
                self.assertEqual(self.ids(self.path+"issues/"), {str(ordinary.pk)})
                self.assertEqual(self.ids(self.sprint), set())
                self.assertEqual(self.ids(self.intake+"?expand=issue_inbox"), {issue_id})

        accepted = self.decide(entry, {"status": 1})
        self.assertEqual(accepted["issue_inbox"][0]["status"], 1)
        self.assertEqual(accepted["state_id"], str(self.ready.pk))
        self.assertIsNone(entry.snoozed_till)
        self.assertIsNone(entry.duplicate_to)
        self.assertEqual(self.ids(self.sprint), {issue_id})
        self.assertEqual(self.ids(self.path+"issues/"), {str(ordinary.pk),issue_id})

    def test_cycle_totals_and_assignment(self):
        entry = self.submit()
        normal = Issue.objects.create(project=self.project, name="Normal", estimate_point=2)
        result = self.client.post(self.sprint, {"issues":[str(normal.pk), str(entry.issue_id)]},format="json")
        self.assertEqual(result.status_code,400)
        self.assertFalse(CycleIssue.objects.exists())
        CycleIssue.objects.create(project=self.project, cycle=self.cycle, issue=entry.issue)
        Issue.objects.filter(pk=entry.issue_id).update(estimate_point=3, state=self.ready)
        response = self.client.get(self.path+"cycles/")
        self.assertEqual(response.status_code, 200, response.content[:500])
        self.assertEqual(response.json()[0]["total_issues"], 0)
        self.assertEqual(self.ids(self.sprint),set())
        self.decide(entry, {"status":1})
        response = self.client.get(self.path+"cycles/").json()[0]
        self.assertEqual(response["total_issues"], 1)
        self.assertEqual(response["total_estimates"], 3)

    def test_non_members_cannot_accept_their_own_requests(self):
        entry = self.submit()
        ProjectMember.objects.filter(project=self.project,member=self.user).update(role=10)
        InboxIssue.objects.filter(pk=entry.pk).update(created_by=self.user)
        self.decide(entry, {"status":1},403)
        self.decide(entry, {"issue":{"name":"Clarified request"}})
        self.assertEqual(entry.issue.name,"Clarified request")
        self.assertFalse(Issue.issue_objects.exists())

    def test_decision_validation_is_atomic(self):
        entry = self.submit()
        wrong_project=Project.objects.create(name="Other",identifier="OTHER",workspace=self.workspace)
        target=Issue.objects.create(project=wrong_project, name="In another project")
        for data in (
            {"status": 7}, {"status":0}, {"status":0,"snoozed_till":timezone.now().isoformat()},
            {"status":2}, {"status":2,"duplicate_to":str(entry.issue_id)},
            {"status":2,"duplicate_to":str(target.pk)}, {"inbox":str(uuid4())},
        ):
            self.decide(entry, {**data, "issue":{"name":"Must roll back"}},400)
            self.assertEqual(entry.issue.name,"Please fix this")
            self.assertEqual(entry.status,-2)
        self.decide(entry, {"issue":{"state_id":str(self.ready.pk)}},400)
        self.ready.delete()
        self.decide(entry, {"status":1,"issue":{"name":"Also rolls back"}},400)
        self.assertEqual(entry.issue.name,"Please fix this")
        self.assertEqual(entry.status,-2)

    def test_published_withdrawal_cannot_promote_issue(self):
        ProjectDeployBoard.objects.create(project=self.project, inbox=self.inbox)
        entry=self.submit(self.public)
        self.assertEqual(self.ids(self.path+"issues/"), set())
        InboxIssue.objects.filter(pk=entry.pk).update(created_by=self.user)
        result=self.client.delete(f"{self.public}{entry.pk}/")
        self.assertEqual(result.status_code,204)
        self.assertFalse(Issue.objects.filter(pk=entry.issue_id).exists())

    def test_versioned_api_and_legacy_decline(self):
        entry=self.submit(self.v1+"inbox-issues/")
        cancelled=State.objects.create(project=self.project,name="Cancelled",group="cancelled",color="#001122")
        InboxIssue.objects.filter(pk=entry.pk).update(status=-1)
        Issue.objects.filter(pk=entry.issue_id).update(state=cancelled)
        self.assertEqual(self.ids(self.path+"issues/"),set())
        self.decide(entry, {"status":1},versioned=True)
        self.assertEqual(entry.issue.state,self.ready)
        self.assertEqual(self.ids(self.path+"issues/"),{str(entry.issue_id)})
        self.assertEqual(self.client.delete(f"{self.intake}{entry.issue_id}/").status_code,204)
        self.assertTrue(Issue.issue_objects.filter(pk=entry.issue_id).exists())

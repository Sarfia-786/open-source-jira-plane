"""PostgreSQL regressions for Intake isolation and explicit acceptance."""

from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from plane.db.models import (
    Cycle,
    CycleIssue,
    Inbox,
    InboxIssue,
    Issue,
    IssueAssignee,
    Module,
    ModuleIssue,
    Project,
    ProjectDeployBoard,
    ProjectMember,
    State,
    User,
    Workspace,
    WorkspaceMember,
)


@override_settings(
    CACHES={
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
    }
)
class IntakeTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(email="member@example.com")
        cls.workspace = Workspace.objects.create(
            name="Test", slug="test", owner=cls.user
        )
        WorkspaceMember.objects.create(
            workspace=cls.workspace, member=cls.user, role=20
        )
        cls.project = Project.objects.create(
            name="Test",
            identifier="TEST",
            workspace=cls.workspace,
            inbox_view=True,
        )
        ProjectMember.objects.create(
            project=cls.project, member=cls.user, role=15
        )
        cls.ready = State.objects.create(
            project=cls.project,
            name="Todo",
            group="unstarted",
            default=True,
            color="#000000",
        )
        cls.inbox = Inbox.objects.create(
            project=cls.project, name="Requests", is_default=True
        )
        cls.cycle = Cycle.objects.create(
            project=cls.project, name="Sprint", owned_by=cls.user
        )
        cls.path = f"/api/workspaces/test/projects/{cls.project.pk}/"
        cls.intake = cls.path + f"inboxes/{cls.inbox.pk}/inbox-issues/"
        cls.sprint = cls.path + f"cycles/{cls.cycle.pk}/cycle-issues/"
        cls.v1 = cls.path.replace("/api/", "/api/v1/")
        cls.public = f"/api/public/workspaces/test/project-boards/{cls.project.pk}/inboxes/{cls.inbox.pk}/inbox-issues/"

    def setUp(self):
        self.client.force_authenticate(self.user)
        for task in (
            "plane.bgtasks.issue_activites_task.issue_activity",
            "plane.bgtasks.webhook_task.send_webhook",
        ):
            mock = patch(task + ".delay")
            mock.start()
            self.addCleanup(mock.stop)

    def submit(self, path=None):
        response = self.client.post(
            path or self.intake + "?expand=issue_inbox",
            {
                "issue": {
                    "name": "Please fix this",
                    "state_id": str(self.ready.pk),
                },
                "status": 1,
            },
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
            f"{url}{entry.issue_id}/?expand=issue_inbox"
            if not versioned
            else f"{url}{entry.issue_id}/",
            data,
            format="json",
        )
        self.assertEqual(
            response.status_code, expected, response.content[:500]
        )
        entry.refresh_from_db()
        return response.json()

    def ids(self, url):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.content[:500])
        return {row["id"] for row in response.json()}

    def test_status_controls_board_and_legacy_cycle_membership(self):
        entry = self.submit()
        ordinary = Issue.objects.create(
            project=self.project, name="Already on board"
        )
        CycleIssue.objects.create(
            project=self.project, cycle=self.cycle, issue=entry.issue
        )
        issue_id = str(entry.issue_id)
        for decision in (
            {"status": -2},
            {
                "status": 0,
                "snoozed_till": (
                    timezone.now() + timedelta(days=2)
                ).isoformat(),
            },
            {"status": -1},
            {"status": 2, "duplicate_to": str(ordinary.pk)},
        ):
            with self.subTest(status=decision["status"]):
                self.decide(entry, decision)
                self.assertEqual(entry.issue.state.name, "Triage")
                self.assertEqual(
                    self.ids(self.path + "issues/"), {str(ordinary.pk)}
                )
                self.assertEqual(self.ids(self.sprint), set())
                self.assertEqual(
                    self.ids(self.intake + "?expand=issue_inbox"), {issue_id}
                )

        accepted = self.decide(entry, {"status": 1})
        self.assertEqual(accepted["issue_inbox"][0]["status"], 1)
        self.assertEqual(accepted["state_id"], str(self.ready.pk))
        self.assertIsNone(entry.snoozed_till)
        self.assertIsNone(entry.duplicate_to)
        self.assertEqual(self.ids(self.sprint), {issue_id})
        self.assertEqual(
            self.ids(self.path + "issues/"), {str(ordinary.pk), issue_id}
        )

    def test_cycle_totals_and_assignment(self):
        entry = self.submit()
        normal = Issue.objects.create(
            project=self.project, name="Normal", estimate_point=2
        )
        result = self.client.post(
            self.sprint,
            {"issues": [str(normal.pk), str(entry.issue_id)]},
            format="json",
        )
        self.assertEqual(result.status_code, 400)
        self.assertFalse(CycleIssue.objects.exists())
        CycleIssue.objects.create(
            project=self.project, cycle=self.cycle, issue=entry.issue
        )
        IssueAssignee.objects.create(
            project=self.project, issue=entry.issue, assignee=self.user
        )
        Issue.objects.filter(pk=entry.issue_id).update(
            estimate_point=3, state=self.ready
        )
        response = self.client.get(self.path + "cycles/")
        self.assertEqual(response.status_code, 200, response.content[:500])
        self.assertEqual(response.json()[0]["total_issues"], 0)
        self.assertEqual(response.json()[0]["assignees"], [])
        self.assertEqual(self.ids(self.sprint), set())
        self.decide(entry, {"status": 1})
        response = self.client.get(self.path + "cycles/").json()[0]
        self.assertEqual(response["total_issues"], 1)
        self.assertEqual(response["total_estimates"], 3)
        self.assertEqual(response["assignees"][0]["id"], str(self.user.pk))

    def test_mixed_and_empty_board_metrics(self):
        entry = self.submit()
        active = Issue.objects.create(
            project=self.project, name="Active", state=self.ready, estimate_point=2
        )
        Issue.objects.filter(pk=entry.issue_id).update(state=self.ready, estimate_point=3)
        empty = Cycle.objects.create(
            project=self.project, name="Empty", owned_by=self.user
        )
        module = Module.objects.create(project=self.project, name="Mixed")
        for issue in (active, entry.issue):
            CycleIssue.objects.create(project=self.project, issue=issue, cycle=self.cycle)
            ModuleIssue.objects.create(project=self.project, issue=issue, module=module)

        for accepted, total, points in ((False, 1, 2), (True, 2, 5)):
            if accepted:
                self.decide(entry, {"status": 1})
            response = self.client.get(self.path + "cycles/")
            self.assertEqual(response.status_code, 200)
            cycles = {row["id"]: row for row in response.json()}
            self.assertEqual(cycles[str(empty.pk)]["total_issues"], 0)
            cycle = cycles[str(self.cycle.pk)]
            self.assertEqual(cycle["total_estimates"], points)
            response = self.client.get(self.path + "modules/")
            self.assertEqual(response.status_code, 200)
            for row in (cycle, response.json()[0]):
                self.assertEqual(row["total_issues"], total)
                self.assertEqual(row["unstarted_issues"], total)
                self.assertEqual(row["completed_issues"], 0)

    def test_non_members_cannot_accept_their_own_requests(self):
        entry = self.submit()
        ProjectMember.objects.filter(
            project=self.project, member=self.user
        ).update(role=10)
        self.assertEqual(entry.created_by_id, self.user.id)
        self.decide(entry, {"status": 1}, 403)
        self.decide(entry, {"issue": {"name": "Clarified request"}})
        self.assertEqual(entry.issue.name, "Clarified request")
        self.assertFalse(Issue.issue_objects.exists())

    def test_workspace_downgrade_revokes_triage_on_both_apis(self):
        entry = self.submit()
        # A project membership can outlive the user's workspace write access.
        WorkspaceMember.objects.filter(
            workspace=self.workspace, member=self.user
        ).update(role=10)
        for versioned in (False, True):
            with self.subTest(versioned=versioned):
                self.decide(entry, {"status": 1}, 403, versioned=versioned)
                self.assertEqual(entry.status, InboxIssue.Status.PENDING)
                self.assertFalse(Issue.issue_objects.exists())
        self.decide(entry, {"issue": {"name": "More details"}})
        self.assertEqual(entry.issue.name, "More details")

    def test_decision_validation_is_atomic(self):
        entry = self.submit()
        wrong_project = Project.objects.create(
            name="Other", identifier="OTHER", workspace=self.workspace
        )
        target = Issue.objects.create(
            project=wrong_project, name="In another project"
        )
        for data in (
            {"status": 7},
            {"status": 0},
            {"status": 0, "snoozed_till": timezone.now().isoformat()},
            {"status": 2},
            {"status": 2, "duplicate_to": str(entry.issue_id)},
            {"status": 2, "duplicate_to": str(target.pk)},
            {"inbox": str(uuid4())},
        ):
            self.decide(
                entry, {**data, "issue": {"name": "Must roll back"}}, 400
            )
            self.assertEqual(entry.issue.name, "Please fix this")
            self.assertEqual(entry.status, -2)
        self.decide(entry, {"issue": {"state_id": str(self.ready.pk)}}, 400)
        self.ready.delete()
        self.decide(
            entry, {"status": 1, "issue": {"name": "Also rolls back"}}, 400
        )
        self.assertEqual(entry.issue.name, "Please fix this")
        self.assertEqual(entry.status, -2)

    def test_published_withdrawal_cannot_promote_issue(self):
        ProjectDeployBoard.objects.create(
            project=self.project, inbox=self.inbox
        )
        entry = self.submit(self.public)
        self.assertEqual(self.ids(self.path + "issues/"), set())
        self.assertEqual(entry.created_by_id, self.user.id)
        result = self.client.delete(f"{self.public}{entry.pk}/")
        self.assertEqual(result.status_code, 204)
        self.assertFalse(Issue.objects.filter(pk=entry.issue_id).exists())

    def test_versioned_api_and_legacy_decline(self):
        entry = self.submit(self.v1 + "inbox-issues/")
        cancelled = State.objects.create(
            project=self.project,
            name="Cancelled",
            group="cancelled",
            color="#001122",
        )
        InboxIssue.objects.filter(pk=entry.pk).update(status=-1)
        Issue.objects.filter(pk=entry.issue_id).update(state=cancelled)
        self.assertEqual(self.ids(self.path + "issues/"), set())
        self.decide(entry, {"status": 1}, versioned=True)
        self.assertEqual(entry.issue.state, self.ready)
        self.assertEqual(
            self.ids(self.path + "issues/"), {str(entry.issue_id)}
        )
        self.assertEqual(
            self.client.delete(f"{self.intake}{entry.issue_id}/").status_code,
            204,
        )
        self.assertTrue(Issue.issue_objects.filter(pk=entry.issue_id).exists())

    def test_module_totals_and_versioned_assignments(self):
        entry = self.submit()
        module = Module.objects.create(project=self.project, name="Planning")
        links = f"modules/{module.pk}/"
        for path in (
            self.path + links + "issues/",
            self.v1 + links + "module-issues/",
            self.v1 + f"cycles/{self.cycle.pk}/cycle-issues/",
        ):
            with self.subTest(path=path):
                result = self.client.post(
                    path, {"issues": [str(entry.issue_id)]}, format="json"
                )
                self.assertEqual(result.status_code, 400, result.content[:500])
        self.assertFalse(ModuleIssue.objects.exists())
        self.assertFalse(CycleIssue.objects.exists())
        ModuleIssue.objects.create(
            project=self.project, issue=entry.issue, module=module
        )
        self.assertEqual(self.ids(self.path + links + "issues/"), set())
        response = self.client.get(self.path + "modules/")
        self.assertEqual(response.status_code, 200, response.content[:500])
        self.assertEqual(response.json()[0]["total_issues"], 0)
        self.decide(
            entry,
            {
                "status": 0,
                "snoozed_till": (
                    timezone.now() + timedelta(hours=2)
                ).isoformat(),
            },
        )
        self.decide(entry, {"status": 1})
        self.assertIsNone(entry.snoozed_till)
        self.assertEqual(
            self.ids(self.path + links + "issues/"), {str(entry.issue_id)}
        )
        self.assertEqual(
            self.client.get(self.path + "modules/").json()[0]["total_issues"],
            1,
        )

    def test_active_endpoints_cannot_bypass_triage(self):
        entry = self.submit()
        triage = entry.issue.state
        for base in (self.path, self.v1):
            result = self.client.patch(
                base + f"issues/{entry.issue_id}/",
                {"state": str(self.ready.pk), "state_id": str(self.ready.pk)},
                format="json",
            )
            self.assertEqual(result.status_code, 404, result.content[:500])
        default = self.client.post(
            self.path + f"states/{triage.pk}/mark-default/"
        )
        self.assertEqual(default.status_code, 404, default.content[:500])
        rename = self.client.patch(
            self.v1 + f"states/{triage.pk}/",
            {"name": "Backlog"},
            format="json",
        )
        self.assertEqual(rename.status_code, 404, rename.content[:500])
        self.ready.refresh_from_db()
        self.assertTrue(self.ready.default)
        self.assertEqual(self.ids(self.path + "states/"), {str(self.ready.pk)})
        self.assertEqual(self.ids(self.path + "issues/"), set())

    def test_legacy_links_and_orphan_triage(self):
        entry = self.submit()
        triage = entry.issue.state
        InboxIssue.objects.create(
            project=self.project,
            inbox=Inbox.objects.create(
                project=self.project, name="Other inbox"
            ),
            issue=entry.issue,
        )
        self.decide(entry, {"status": 1})
        self.assertEqual(self.ids(self.path + "issues/"), set())
        InboxIssue.objects.exclude(pk=entry.pk).delete()
        self.assertEqual(
            self.ids(self.path + "issues/"), {str(entry.issue_id)}
        )
        Issue.objects.create(project=self.project, state=triage, name="Orphan")
        self.assertEqual(
            self.ids(self.path + "issues/"), {str(entry.issue_id)}
        )

    def test_accepted_request_can_join_sprint_alongside_existing_link(self):
        entry = self.submit()
        self.decide(entry, {"status": 1})
        old = Cycle.objects.create(
            project=self.project, name="Previous", owned_by=self.user
        )
        ordinary = Issue.objects.create(project=self.project, name="Regular")
        CycleIssue.objects.create(
            project=self.project, cycle=old, issue=ordinary
        )
        ids = [str(ordinary.pk), str(entry.issue_id)]
        res = self.client.post(
            self.sprint, {"issues": ids + [ids[0]]}, format="json"
        )
        self.assertEqual(res.status_code, 200, res.content[:500])
        self.assertEqual(self.ids(self.sprint), set(ids))
        self.assertEqual(
            CycleIssue.objects.filter(cycle=self.cycle).count(), 2
        )
        self.assertFalse(CycleIssue.objects.filter(cycle=old).exists())

    def test_only_published_inbox_receives_requests_and_public_cannot_accept(
        self,
    ):
        other = Inbox.objects.create(project=self.project, name="Other inbox")
        ProjectDeployBoard.objects.create(
            project=self.project, inbox=self.inbox
        )
        response = self.client.post(
            self.public.replace(str(self.inbox.pk), str(other.pk)),
            {"issue": {"name": "Wrong inbox"}},
            format="json",
        )
        self.assertEqual(response.status_code, 404, response.content[:500])
        self.assertFalse(Issue.objects.exists())
        entry = self.submit(self.public)
        res = self.client.patch(
            f"{self.public}{entry.pk}/", {"status": 1}, format="json"
        )
        self.assertEqual(res.status_code, 400, res.content[:500])
        edit = self.client.patch(
            f"{self.public}{entry.pk}/",
            {"issue": {"name": "Fixed typo", "state_id": str(self.ready.id)}},
            format="json",
        )
        self.assertEqual(edit.status_code, 200, edit.content[:500])
        entry.refresh_from_db()
        self.assertEqual(entry.issue.name, "Fixed typo")
        self.assertEqual(entry.issue.state.name, "Triage")
        self.assertFalse(Issue.issue_objects.exists())
        self.assertEqual(self.ids(self.public), {str(entry.issue_id)})

    def test_reject_invalid_request_and_schedule_activity_only_after_commit(
        self,
    ):
        from plane.bgtasks.issue_activites_task import issue_activity

        for payload in (
            {},
            {"name": "  "},
            {"name": "Example", "priority": "invalid"},
        ):
            response = self.client.post(
                self.intake, {"issue": payload}, format="json"
            )
            self.assertEqual(response.status_code, 400, response.content[:500])
        self.assertFalse(Issue.objects.exists())
        with self.captureOnCommitCallbacks(execute=True):
            entry = self.submit()
            issue_activity.delay.assert_not_called()
        issue_activity.delay.assert_called_once()
        self.assertEqual(
            issue_activity.delay.call_args.kwargs["issue_id"],
            str(entry.issue_id),
        )

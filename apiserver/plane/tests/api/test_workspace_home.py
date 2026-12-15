from unittest.mock import patch

from django.test import override_settings
from rest_framework.test import APITestCase

from plane.app.views.workspace.recent_visit import HISTORY_LIMIT
from plane.db.models import (
    Cycle,
    Dashboard,
    DashboardWidget,
    HomeDraft,
    Issue,
    IssueView,
    Module,
    Page,
    Project,
    ProjectMember,
    RecentVisit,
    State,
    User,
    Widget,
    Workspace,
    WorkspaceMember,
)


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)
class WorkspaceHomeTests(APITestCase):
    root = "/api/workspaces/studio/home/"

    @classmethod
    def setUpTestData(cls):
        cls.alice, cls.bob, cls.visitor = [
            User.objects.create(
                username=name, email=f"{name}@example.com", display_name=name
            )
            for name in ("alice", "bob", "visitor")
        ]
        cls.space = Workspace.objects.create(
            name="Studio", slug="studio", owner=cls.alice
        )
        cls.other = Workspace.objects.create(
            name="Other", slug="other", owner=cls.alice
        )
        cls.member = WorkspaceMember.objects.create(
            workspace=cls.space, member=cls.alice, role=20
        )
        WorkspaceMember.objects.create(workspace=cls.other, member=cls.alice, role=20)
        cls.bob_member = WorkspaceMember.objects.create(
            workspace=cls.space, member=cls.bob, role=15
        )
        cls.project, cls.private, cls.outside = [
            Project.objects.create(
                workspace=workspace, name=name, identifier=name[:3], network=0
            )
            for name, workspace in [
                ("Alpha", cls.space),
                ("Private", cls.space),
                ("Outside", cls.other),
            ]
        ]
        cls.access = ProjectMember.objects.create(
            project=cls.project, member=cls.alice, role=15
        )
        ProjectMember.objects.create(project=cls.project, member=cls.bob, role=20)
        ProjectMember.objects.create(project=cls.private, member=cls.bob, role=20)
        ProjectMember.objects.create(project=cls.outside, member=cls.alice, role=20)
        State.objects.create(
            project=cls.project, name="Open", group="started", default=True
        )
        cls.issue = Issue.objects.create(project=cls.project, name="Review budget")

    def setUp(self):
        self.client.force_authenticate(self.alice)

    def post(self, path, data, code=201):
        response = self.client.post(self.root + path, data, format="json")
        self.assertEqual(response.status_code, code, response.content[:260])
        return response.json()

    def edit(self, path, data, code=200):
        response = self.client.patch(self.root + path, data, format="json")
        self.assertEqual(response.status_code, code, response.content[:260])
        return response.json()

    def read(self, path=""):
        response = self.client.get(self.root + path)
        self.assertEqual(response.status_code, 200, response.content[:260])
        return response.json()

    def test_layout_is_ordered_and_specific_to_user_and_workspace(self):
        original = self.read()
        self.assertEqual([p["name"] for p in original["projects"]], ["Alpha"])
        self.assertEqual(len(original["widgets"]), 5)
        self.edit("", {"widgets": ["stickies", "quick-links"]})
        self.assertEqual(self.read()["widgets"], ["stickies", "quick-links"])
        self.edit("", {"widgets": ["stickies", "stickies"]}, 400)
        self.edit("", {"widgets": ["invalid"]}, 400)
        self.edit("", {"widgets": []})
        self.assertEqual(self.read()["widgets"], [])
        self.assertEqual(
            self.client.get("/api/workspaces/other/home/").json()["widgets"],
            original["widgets"],
        )
        self.client.force_authenticate(self.bob)
        self.assertEqual(self.read()["widgets"], original["widgets"])

    def test_active_membership_required_for_each_endpoint(self):
        WorkspaceMember.objects.filter(pk=self.member.id).update(is_active=False)
        for user in (self.alice, self.visitor, None):
            self.client.force_authenticate(user)
            for path in ("", "drafts/", "recent-visits/", "quick-links/", "stickies/"):
                self.assertIn(self.client.get(self.root + path).status_code, (401, 403))
                self.assertIn(
                    self.client.post(self.root + path, {}, format="json").status_code,
                    (401, 403),
                )

    def test_private_items_cannot_be_reassigned_or_accessed_by_another_member(self):
        for path, data in [
            ("quick-links/", {"title": "Docs", "url": "https://example.com"}),
            ("stickies/", {"body": "For my eyes only", "color": "blue"}),
            ("drafts/", {"name": "A personal task"}),
            ("recent-visits/", {"kind": "issue", "entity_id": str(self.issue.id)}),
        ]:
            with self.subTest(path=path):
                row = self.post(path, {**data, "membership": str(self.bob_member.id)})
                detail = path + row["id"] + "/"
                self.assertEqual(self.read(detail), row)
                self.assertEqual(
                    self.client.get("/api/workspaces/other/home/" + detail).status_code,
                    404,
                )
                self.client.force_authenticate(self.bob)
                self.assertEqual(self.read(path), [])
                self.assertEqual(self.client.get(self.root + detail).status_code, 404)
                self.assertEqual(
                    self.client.delete(self.root + detail).status_code, 404
                )
                if path != "recent-visits/":
                    self.edit(detail, data, 404)
                if path == "drafts/":
                    self.post(detail + "publish/", {}, 404)
                self.client.force_authenticate(self.alice)
                self.assertEqual(self.read(path), [row])
                self.assertEqual(
                    self.client.delete(self.root + detail).status_code, 204
                )
                self.assertEqual(self.read(path), [])

    def test_link_pin_order_rename_and_url_validation(self):
        path = "quick-links/"
        for url in (
            "javascript:alert(1)",
            "data:text/html,hello",
            "ftp://example.org",
            "https://user:pass@example.org",
            "https://example.org:99999/docs",
            "http://example.org:0",
        ):
            self.post(path, {"title": "Bad", "url": url}, 400)
        first = self.post(path, {"title": "Docs", "url": "https://example.org/guide"})
        other = self.post(
            path, {"title": "Tasks", "url": "http://example.org", "pinned": False}
        )
        self.assertEqual(self.read(path), [first, other])
        item = self.edit(
            path + other["id"] + "/", {"pinned": True, "title": "Weekly tasks"}
        )
        self.assertEqual(self.read(path), [item, first])

    def test_sticky_updates_and_limits(self):
        for bad in (
            {"body": "  "},
            {"body": "a" * 4001},
            {"body": "hello", "color": "unknown"},
        ):
            self.post("stickies/", bad, 400)
        row = self.post("stickies/", {"body": "Review"})
        self.edit(
            "stickies/" + row["id"] + "/",
            {"color": "rose", "body": "Friday\nReview PR"},
        )
        saved = self.read("stickies/")[0]
        self.assertEqual((saved["body"], saved["color"]), ("Friday\nReview PR", "rose"))

    def visit(self, kind, item, code=201):
        return self.post(
            "recent-visits/",
            {"kind": kind, "entity_id": str(item.id), "name": "ignored"},
            code,
        )

    def test_visit_targets_scoped_ordered_and_rechecked(self):
        page = Page.objects.create(project=self.project, owned_by=self.bob, name="Team")
        cycle = Cycle.objects.create(
            project=self.project, owned_by=self.alice, name="Week"
        )
        module = Module.objects.create(project=self.project, name="Design")
        view = IssueView.objects.create(project=self.project, name="Review", query={})
        self.visit("project", self.private, 404)
        self.visit("project", self.outside, 404)
        self.visit(
            "issue",
            Issue.objects.create(project=self.project, name="Draft", is_draft=True),
            404,
        )
        for kind, item in (
            ("project", self.project),
            ("cycle", cycle),
            ("module", module),
            ("view", view),
            ("issue", self.issue),
            ("page", page),
        ):
            self.assertEqual(self.visit(kind, item)["name"], item.name)
        self.visit("issue", self.issue, 200)
        Issue.objects.filter(pk=self.issue.id).update(name="Updated title")
        self.assertEqual(self.read("recent-visits/")[0]["name"], "Updated title")
        Page.objects.filter(pk=page.id).update(access=1)
        self.visit("page", page, 404)
        IssueView.objects.filter(pk=view.id).update(access=0)
        Project.objects.filter(pk=self.project.id).update(module_view=False)
        self.assertEqual(
            [v["kind"] for v in self.read("recent-visits/")],
            ["issue", "cycle", "project"],
        )
        ProjectMember.objects.filter(pk=self.access.id).update(is_active=False)
        self.assertEqual(self.read("recent-visits/"), [])

    def test_history_limit_and_clear(self):
        for i in range(HISTORY_LIMIT + 1):
            self.visit(
                "issue", Issue.objects.create(name=f"Issue {i}", project=self.project)
            )
        self.assertEqual(RecentVisit.objects.count(), HISTORY_LIMIT)
        self.assertEqual(self.read("recent-visits/")[-1]["name"], "Issue 1")
        self.client.force_authenticate(self.bob)
        self.visit("issue", self.issue)
        self.client.force_authenticate(self.alice)
        self.assertEqual(
            self.client.delete(self.root + "recent-visits/clear/").status_code, 204
        )
        self.assertEqual(self.read("recent-visits/"), [])
        self.assertEqual(RecentVisit.objects.get().membership, self.bob_member)

    @patch("plane.app.views.workspace.draft.send_webhook.delay")
    @patch("plane.app.views.workspace.draft.issue_activity.delay")
    def test_publish_once_through_issue_creation(self, activity, webhook):
        draft = self.post(
            "drafts/", {"name": "New idea", "description": "<b>plain</b>\nnext"}
        )
        detail = "drafts/" + draft["id"] + "/"
        self.post(detail + "publish/", {}, 400)
        self.edit(detail, {"project_id": str(self.project.id), "name": "Reviewed"})
        self.assertEqual(Issue.objects.count(), 1)
        with self.captureOnCommitCallbacks(execute=True):
            created = self.post(detail + "publish/", {})
        issue = Issue.issue_objects.get(pk=created["id"])
        self.assertEqual(
            (issue.project, issue.created_by, issue.name),
            (self.project, self.alice, "Reviewed"),
        )
        self.assertEqual(
            issue.description_html, "<p>&lt;b&gt;plain&lt;/b&gt;<br>next</p>"
        )
        self.assertEqual(self.read("drafts/"), [])
        self.post(detail + "publish/", {}, 404)
        self.assertEqual(Issue.objects.count(), 2)
        activity.assert_called_once()
        webhook.assert_called_once()

    def test_workspace_role_limits_draft_publication(self):
        self.client.force_authenticate(self.bob)
        payload = {"name": "Private draft", "project_id": str(self.project.id)}
        draft = self.post("drafts/", payload)
        for role in (10, 5):
            WorkspaceMember.objects.filter(pk=self.bob_member.pk).update(role=role)
            self.assertEqual(self.read()["projects"], [])
            self.post("drafts/", payload, 400)
            self.post("drafts/" + draft["id"] + "/publish/", {}, 404)
        self.assertTrue(HomeDraft.objects.filter(pk=draft["id"]).exists())

    def test_draft_project_role_and_revocation(self):
        for project in (self.private, self.outside):
            self.post(
                "drafts/", {"name": "Blocked", "project_id": str(project.id)}, 400
            )
        draft = self.post(
            "drafts/", {"name": "Test", "project_id": str(self.project.id)}
        )
        ProjectMember.objects.filter(pk=self.access.id).update(role=10)
        self.assertEqual(self.read()["projects"], [])
        self.post("drafts/" + draft["id"] + "/publish/", {}, 404)
        self.assertTrue(HomeDraft.objects.filter(pk=draft["id"]).exists())
        self.post(
            "drafts/", {"name": "Blocked", "project_id": str(self.project.id)}, 400
        )

    def test_project_draft_links_are_scoped_to_creator(self):
        for project, author in [
            (self.project, self.alice),
            (self.project, self.bob),
            (self.outside, self.alice),
        ]:
            item = Issue.objects.create(
                name=author.username, project=project, is_draft=True
            )
            Issue.objects.filter(pk=item.id).update(created_by=author)
        self.assertEqual(
            [draft["name"] for draft in self.read()["project_drafts"]], ["alice"]
        )

    def test_existing_overview_is_preserved_and_owned_by_caller(self):
        path = "/api/workspaces/studio/dashboard/"
        result = self.client.get(path, {"dashboard_type": "home"})
        self.assertEqual(result.status_code, 200)
        dashboard_id = result.json()["dashboard"]["id"]
        self.assertTrue(
            Dashboard.objects.filter(pk=dashboard_id, owned_by=self.alice).exists()
        )
        self.assertTrue(
            any(widget["is_visible"] for widget in result.json()["widgets"])
        )
        self.assertEqual(self.client.get(path + dashboard_id + "/").status_code, 200)
        self.client.force_authenticate(self.bob)
        self.assertEqual(self.client.get(path + dashboard_id + "/").status_code, 404)

    def test_legacy_widget_updates_require_ownership(self):
        dashboard = Dashboard.objects.create(name="Home", owned_by=self.alice)
        widget = Widget.objects.create(key="assigned_issues")
        row = DashboardWidget.objects.create(widget=widget, dashboard=dashboard)
        self.client.force_authenticate(self.bob)
        response = self.client.patch(
            f"/api/dashboard/{dashboard.id}/widgets/{widget.id}/",
            {"is_visible": False},
            format="json",
        )
        self.assertEqual(response.status_code, 404)
        row.refresh_from_db()
        self.assertTrue(row.is_visible)

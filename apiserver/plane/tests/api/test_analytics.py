import csv
import io
from datetime import date, datetime, timezone
from unittest.mock import patch

from django.core import mail
from django.test import override_settings
from kombu.exceptions import OperationalError
from rest_framework.test import APITestCase

from plane.bgtasks.analytic_plot_export import analytic_export_task
from plane.db.models import (
    AnalyticView,
    Cycle,
    CycleIssue,
    Issue,
    IssueAssignee,
    IssueLabel,
    Label,
    Module,
    ModuleIssue,
    Project,
    ProjectMember,
    State,
    User,
    Workspace,
    WorkspaceMember,
)
from plane.utils.analytics import CHART_TYPES, DIMENSIONS


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class AnalyticsTests(APITestCase):
    base = "/api/workspaces/metrics/"
    params = {"x_axis": "priority", "y_axis": "issue_count"}

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(
            username="reports",
            email="reports@example.com",
            user_timezone="Asia/Kolkata",
            display_name="Reports",
        )
        cls.workspace = Workspace.objects.create(
            name="Metrics", slug="metrics", owner=cls.user
        )
        WorkspaceMember.objects.create(
            workspace=cls.workspace, member=cls.user, role=20
        )
        other = Workspace.objects.create(name="Outside", slug="outside", owner=cls.user)
        cls.alpha, cls.beta, cls.hidden, cls.foreign = [
            Project.objects.create(
                workspace=workspace, name=name, identifier=name[:3].upper(), network=0
            )
            for workspace, name in [
                (cls.workspace, "Alpha"),
                (cls.workspace, "Beta"),
                (cls.workspace, "Private"),
                (other, "Outside"),
            ]
        ]
        for project in (cls.alpha, cls.beta, cls.hidden, cls.foreign):
            ProjectMember.objects.create(
                project=project,
                member=cls.user,
                role=20,
                is_active=project != cls.hidden,
            )
            State.objects.create(
                project=project, name="Open", group="started", default=True
            )
        cls.selected = Issue.objects.create(
            project=cls.alpha,
            name="Selected",
            priority="high",
            estimate_point=3,
            start_date=date(2026, 11, 1),
        )
        Issue.objects.create(
            project=cls.alpha,
            name="Another",
            priority="high",
            estimate_point=3,
            start_date=date(2026, 2, 1),
        )
        Issue.objects.create(
            project=cls.beta, name="Low", priority="low", estimate_point=2
        )
        Issue.objects.create(project=cls.beta, name="Unestimated", priority="medium")
        Issue.objects.create(project=cls.alpha, name="Draft", is_draft=True)
        Issue.objects.create(
            project=cls.alpha, name="Archived", archived_at=date(2026, 2, 1)
        )
        for project in (cls.hidden, cls.foreign):
            Issue.objects.create(
                project=project, name="Excluded", priority="urgent", estimate_point=7
            )

        cls.cycle = Cycle.objects.create(
            project=cls.alpha, name="Sprint", owned_by=cls.user
        )
        cls.module = Module.objects.create(project=cls.alpha, name="Module")
        CycleIssue.objects.create(
            project=cls.alpha, issue=cls.selected, cycle=cls.cycle
        )
        ModuleIssue.objects.create(
            project=cls.alpha, issue=cls.selected, module=cls.module
        )
        IssueAssignee.objects.create(
            project=cls.alpha, issue=cls.selected, assignee=cls.user
        )
        cls.labels = [
            Label.objects.create(name=name, project=cls.alpha)
            for name in ('Ready, "now"', "=1+1")
        ]
        for label in cls.labels:
            IssueLabel.objects.create(
                project=cls.alpha, issue=cls.selected, label=label
            )

    def setUp(self):
        self.client.force_authenticate(self.user)

    def chart(self, **params):
        response = self.client.get(self.base + "analytics/", {**self.params, **params})
        self.assertEqual(response.status_code, 200, response.content[:400])
        return response.json()

    def test_project_scope_and_measures_for_all_chart_types(self):
        for chart_type in CHART_TYPES:
            with self.subTest(chart_type=chart_type):
                result = self.chart(
                    chart_type=chart_type,
                    segment="project_id",
                    project=[str(self.alpha.id), str(self.beta.id)],
                    y_axis="estimate",
                )
                self.assertEqual(result["chart_type"], chart_type)
                self.assertEqual(result["total"], 4)
                self.assertEqual(result["totals"], {"high": 6, "low": 2, "medium": 0})
                self.assertEqual(
                    [g["label"] for g in result["groups"]],
                    ["ALP · Alpha", "BET · Beta"],
                )
                self.assertEqual(
                    result["distribution"]["high"],
                    [
                        {
                            "dimension": "high",
                            "estimate": 6,
                            "segment": str(self.alpha.id),
                        }
                    ],
                )
        result = self.chart(
            project=f"{self.alpha.id},{self.beta.id}",
            x_axis="project_id",
            group_by="priority",
        )
        self.assertEqual(
            result["totals"], {str(self.alpha.id): 2, str(self.beta.id): 2}
        )
        self.assertEqual(self.chart(project=str(self.alpha.id))["total"], 2)

    def test_all_dimensions_as_groups_and_axes(self):
        for axis in DIMENSIONS:
            partner = "priority" if axis != "priority" else "state_id"
            with self.subTest(axis=axis):
                chart = self.chart(x_axis=axis, segment=partner)
                self.assertEqual(chart["total"], 4)
                self.assertTrue(chart["dimensions"])
                self.assertTrue(chart["groups"])
                reverse = self.chart(x_axis=partner, segment=axis, y_axis="estimate")
                self.assertEqual(sum(reverse["totals"].values()), 8)

    def test_unique_issues_and_overlapping_groups(self):
        labels = ",".join(str(label.id) for label in self.labels)
        for measure, amount in (("estimate", 3), ("issue_count", 1)):
            with self.subTest(measure=measure):
                result = self.chart(labels=labels, segment="labels__id", y_axis=measure)
                self.assertEqual(result["total"], 1)
                self.assertEqual(result["totals"]["high"], amount)
                self.assertEqual(len(result["distribution"]["high"]), 2)
                self.assertEqual(
                    {g["label"] for g in result["groups"]},
                    {l.name for l in self.labels},
                )

    def test_month_order_null_bucket_and_timezone(self):
        result = self.chart(x_axis="start_date")
        self.assertEqual(
            [d["key"] for d in result["dimensions"]], ["2026-02", "2026-11", "None"]
        )
        Issue.objects.filter(pk=self.selected.pk).update(
            created_at=datetime(2026, 1, 31, 20, tzinfo=timezone.utc)
        )
        result = self.chart(x_axis="created_at", cycle=str(self.cycle.id))
        self.assertEqual(result["totals"], {"2026-02": 1})

    def test_only_active_project_memberships_in_this_workspace_contribute(self):
        self.assertEqual(self.chart()["total"], 4)
        for project in (self.hidden, self.foreign):
            self.assertEqual(self.chart(project=str(project.id))["total"], 0)
        self.assertEqual(
            self.client.get(self.base + "default-analytics/").json()["total_issues"], 4
        )

    def test_saved_chart_uses_current_scope_and_group_on_replay(self):
        params = {
            **self.params,
            "segment": "project_id",
            "chart_type": "area",
            "project": [str(self.alpha.id)],
        }
        response = self.client.post(
            self.base + "analytic-view/",
            {"name": "Trend", "query_dict": params},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content[:300])
        view_id = response.json()["id"]
        url = self.base + f"analytic-view/{view_id}/"
        response = self.client.patch(url, {"name": "Renamed"}, format="json")
        self.assertEqual(response.json()["query_dict"], params)
        saved = self.base + f"saved-analytic-view/{view_id}/"
        self.assertEqual(self.client.get(saved).json(), self.chart(**params))
        response = self.client.patch(
            url,
            {"query_dict": {**self.params, "segment": "state__group"}},
            format="json",
        )
        self.assertEqual(response.json()["query"], {})
        AnalyticView.objects.filter(pk=view_id).update(
            query={"project_id": str(self.foreign.id)}
        )
        result = self.client.get(saved).json()
        self.assertEqual(result["total"], 4)
        self.assertEqual(result["groups"][0]["label"], "Started")

    @patch.object(analytic_export_task, "delay")
    def test_invalid_params_never_queued(self, delay):
        for bad in (
            {"x_axis": "workspace__name"},
            {"y_axis": "other"},
            {"segment": "priority"},
            {"chart_type": "scatter"},
            {"project": "oops"},
            {"cycle": "1"},
            {"segment": "bogus"},
        ):
            with self.subTest(bad=bad):
                params = {**self.params, **bad}
                self.assertEqual(
                    self.client.get(self.base + "analytics/", params).status_code, 400
                )
                self.assertEqual(
                    self.client.post(
                        self.base + "export-analytics/", params, format="json"
                    ).status_code,
                    400,
                )
        delay.assert_not_called()

    @patch.object(analytic_export_task, "delay")
    def test_export_is_deferred_and_csv_matches_filtered_chart(self, delay):
        delay.return_value.id = "job-22"
        params = {
            **self.params,
            "chart_type": "donut",
            "cycle": str(self.cycle.id),
            "project": [str(self.alpha.id), str(self.beta.id)],
            "module": str(self.module.id),
            "segment": "labels__id",
            "y_axis": "estimate",
        }
        chart = self.chart(**params)
        response = self.client.post(
            self.base + "export-analytics/",
            {**params, "email": "ignored@example.com"},
            format="json",
        )
        self.assertEqual(response.status_code, 202, response.content[:250])
        self.assertEqual(response.json()["task_id"], "job-22")
        delay.assert_called_once()
        self.assertEqual(mail.outbox, [])
        job = delay.call_args.kwargs
        self.assertNotIn("email", job["data"])
        self.assertEqual(job["data"]["cycle"], [str(self.cycle.id)])
        self.assertEqual(job["data"]["module"], [str(self.module.id)])
        analytic_export_task.run(**job)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])
        name, content, mimetype = mail.outbox[0].attachments[0]
        self.assertEqual((name, mimetype), ("metrics-analytics.csv", "text/csv"))
        rows = list(csv.reader(io.StringIO(content)))
        self.assertEqual(rows[0], ["Priority", "Estimate", "'=1+1", 'Ready, "now"'])
        self.assertEqual(rows[1:], [["High", str(chart["totals"]["high"]), "3", "3"]])

    def test_legacy_job_uses_authorized_recipient_and_empty_csv_has_header(self):
        analytic_export_task.run(
            email=self.user.email,
            slug="metrics",
            data={**self.params, "priority": ["urgent"]},
        )
        self.assertEqual(
            list(csv.reader(io.StringIO(mail.outbox[0].attachments[0][1]))),
            [["Priority", "Issue Count"]],
        )

    @patch.object(
        analytic_export_task,
        "delay",
        side_effect=OperationalError("broker unavailable"),
    )
    def test_queue_failure_is_not_reported_as_success(self, _delay):
        response = self.client.post(
            self.base + "export-analytics/", self.params, format="json"
        )
        self.assertEqual(response.status_code, 503)

    @patch.object(analytic_export_task, "delay")
    def test_admin_check_repeated_at_execution(self, delay):
        WorkspaceMember.objects.filter(
            workspace=self.workspace, member=self.user
        ).update(role=10)
        self.assertEqual(
            self.client.get(self.base + "analytics/", self.params).status_code, 403
        )
        self.assertEqual(
            self.client.post(
                self.base + "export-analytics/", self.params, format="json"
            ).status_code,
            403,
        )
        delay.assert_not_called()
        analytic_export_task.run(
            user_id=str(self.user.id), slug="metrics", data=self.params
        )
        self.assertEqual(mail.outbox, [])

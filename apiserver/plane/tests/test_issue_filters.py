from datetime import date
from unittest.mock import patch

from django.http import QueryDict
from django.test import SimpleTestCase, override_settings
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase

from plane.db.models import (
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
from plane.utils.issue_filters import issue_filters, normalize_filters


class FilterTests(SimpleTestCase):
    def test_same_conditions_for_repeated_csv_and_json(self):
        url = QueryDict(
            "priority=urgent,high&priority=high,null&sub_issue=false&type=active&state_group=completed,started&name=a,b"
        )
        preset = {
            "priority": ["urgent", "high"],
            "sub_issue": False,
            "type": "active",
            "state_group": ["completed", "started"],
            "name": "a,b",
        }
        self.assertEqual(normalize_filters(url), preset)
        expected = {
            "priority__in": ["urgent", "high"],
            "parent__isnull": True,
            "state__group__in": ["started"],
            "name__icontains": "a,b",
        }
        self.assertEqual(issue_filters(url, "GET"), expected)
        self.assertEqual(issue_filters(preset, "POST"), expected)
        self.assertEqual(
            issue_filters(
                {"order_by": "priority", "labels__isnull": True, "priority": ["", None]}
            ),
            {},
        )

    @patch(
        "plane.utils.issue_filters.timezone.localdate", return_value=date(2026, 1, 15)
    )
    def test_relative_and_absolute_bounds(self, _today):
        preset = {
            "updated_at": [
                "2_weeks;before;fromnow",
                "2026-02-01;before",
                "1_months;after;ago",
            ],
            "target_date": "2026-01-25",
        }
        self.assertEqual(
            issue_filters(preset),
            {
                "updated_at__date__lte": "2026-01-29",
                "updated_at__date__gte": "2025-12-16",
                "target_date__gte": "2026-01-25",
                "target_date__lte": "2026-01-25",
            },
        )

    def test_invalid_inputs_fail_closed(self):
        for bad in (
            [],
            {"module": "invalid"},
            {"labels": [{}]},
            {"start_date": "2025-02-30;after"},
            {"target_date": "99999999_weeks;before;ago"},
            {"sub_issue": "maybe"},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValidationError):
                issue_filters(bad)


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)
class FilterAPITests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(email="filters@example.com")
        cls.workspace = Workspace.objects.create(
            name="Filters", slug="filters", owner=cls.user
        )
        WorkspaceMember.objects.create(
            workspace=cls.workspace, member=cls.user, role=20
        )
        project = Project.objects.create(
            workspace=cls.workspace, name="Search", identifier="SRC"
        )
        ProjectMember.objects.create(project=project, member=cls.user, role=20)
        state = State.objects.create(
            project=project, name="In progress", group="started"
        )
        cycle = Cycle.objects.create(project=project, name="Q1", owned_by=cls.user)
        module = Module.objects.create(project=project, name="Search")
        labels = [
            Label.objects.create(name=name, project=project) for name in ("red", "blue")
        ]
        for priority in ("high", "low"):
            issue = Issue.objects.create(
                project=project,
                name=priority,
                priority=priority,
                state=state,
                start_date=date(2026, 1, 1),
                target_date=date(2026, 1, 31),
            )
            CycleIssue.objects.create(issue=issue, project=project, cycle=cycle)
            ModuleIssue.objects.create(issue=issue, project=project, module=module)
            IssueAssignee.objects.create(
                issue=issue, project=project, assignee=cls.user
            )
            for label in labels:
                IssueLabel.objects.create(issue=issue, project=project, label=label)
            if priority == "high":
                cls.issue_id = str(issue.id)
        cls.base = "/api/workspaces/filters/"
        cls.project = f"{cls.base}projects/{project.id}/"
        cls.lists = [
            cls.base + "issues/",
            cls.project + "issues/",
            f"{cls.project}cycles/{cycle.id}/cycle-issues/",
            f"{cls.project}modules/{module.id}/issues/",
        ]
        cls.filters = {
            "state": [str(state.id)],
            "assignees": [str(cls.user.id)],
            "priority": ["urgent", "high"],
            "labels": [str(label.id) for label in labels],
            "cycle": [str(cycle.id)],
            "module": [str(module.id)],
            "start_date": ["2026-01-01;after"],
            "target_date": ["2026-01-01;after", "2026-01-31;before"],
        }

    def setUp(self):
        self.client.force_authenticate(self.user)

    def test_identical_lists_and_no_duplicate_matches(self):
        for url in self.lists:
            with self.subTest(url=url):
                params = {key: ",".join(value) for key, value in self.filters.items()}
                params["priority"] = ["urgent", "high"]
                response = self.client.get(url, params)
                self.assertEqual(response.status_code, 200, response.content[:250])
                self.assertEqual(
                    [row["id"] for row in response.json()], [self.issue_id]
                )
                response = self.client.get(
                    url, {**params, "target_date": "2026-01-30;before"}
                )
                self.assertEqual(response.json(), [])

    def test_view_round_trip_rename_and_clear(self):
        for url in (self.project + "views/", self.base + "views/"):
            with self.subTest(url=url):
                response = self.client.post(
                    url,
                    {
                        "name": "My view",
                        "filters": self.filters,
                        "query": {"id": "ignored"},
                    },
                    format="json",
                )
                self.assertEqual(response.status_code, 201, response.content[:250])
                view = response.json()
                self.assertEqual(view["filters"], self.filters)
                self.assertEqual(view["query"], issue_filters(self.filters))
                self.assertEqual(
                    [
                        str(x.id)
                        for x in Issue.objects.filter(**view["query"]).distinct()
                    ],
                    [self.issue_id],
                )
                detail = f"{url}{view['id']}/"
                response = self.client.patch(detail, {"name": "Renamed"}, format="json")
                self.assertEqual(response.json()["query"], view["query"])
                response = self.client.patch(detail, {"filters": {}}, format="json")
                self.assertEqual(response.json()["query"], {})
                self.assertEqual(self.client.get(detail).json()["filters"], {})

    def test_user_preferences_round_trip(self):
        for prefix in (
            self.project,
            self.project + f"cycles/{self.filters['cycle'][0]}/",
            self.project + f"modules/{self.filters['module'][0]}/",
        ):
            url = prefix + "user-properties/"
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
                payload = {
                    "filters": {
                        **self.filters,
                        "priority": "urgent,high,high",
                        "mentions": None,
                    }
                }
                response = self.client.patch(url, payload, format="json")
                self.assertEqual(response.status_code, 201, response.content[:250])
                self.assertEqual(self.client.get(url).json()["filters"], self.filters)

    def test_legacy_input_and_dynamic_replay(self):
        url = self.project + "views/"
        with patch(
            "plane.utils.issue_filters.timezone.localdate",
            return_value=date(2026, 1, 1),
        ):
            response = self.client.post(
                url,
                {
                    "name": "Next week",
                    "query_data": {
                        "target_date": "1_weeks;before;fromnow",
                        "priority": "high,urgent",
                    },
                    "display_filters": {"sub_issue": False, "type": "active"},
                },
                format="json",
            )
        view = response.json()
        self.assertEqual(view["query"]["target_date__lte"], "2026-01-08")
        self.assertTrue(view["query"]["parent__isnull"])
        self.assertEqual(view["query"]["state__group__in"], ["unstarted", "started"])
        with patch(
            "plane.utils.issue_filters.timezone.localdate",
            return_value=date(2026, 1, 2),
        ):
            refreshed = self.client.get(f"{url}{view['id']}/").json()
        self.assertEqual(refreshed["query"]["target_date__lte"], "2026-01-09")
        self.assertEqual(refreshed["filters"], view["filters"])

    def test_options_are_membership_scoped(self):
        other = Project.objects.create(
            workspace=self.workspace, name="Hidden", identifier="HID"
        )
        ProjectMember.objects.create(project=other, member=self.user, is_active=False)
        Module.objects.create(project=other, name="Hidden")
        url = self.base + "issue-filter-options/"
        result = self.client.get(url).json()
        for key in ("state", "cycle", "module"):
            self.assertEqual([opt["id"] for opt in result[key]], self.filters[key])
        self.assertEqual(
            self.client.get(url, {"project": str(other.id)}).json()["module"], []
        )
        self.client.force_authenticate(
            User.objects.create(email="other@example.com", username="other")
        )
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_malformed_url_and_saved_conditions(self):
        self.assertEqual(
            self.client.get(self.lists[1], {"cycle": "bad"}).status_code, 400
        )
        response = self.client.post(
            self.project + "views/",
            {"name": "Bad", "filters": {"target_date": "bad"}},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

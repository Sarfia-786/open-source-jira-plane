"""Project issue data shared by all export formats."""

from django.db.models import Prefetch

from plane.db.models import Issue, Label, ModuleIssue, User


def issue_rows(export, project_ids):
    issues = (
        Issue.objects.filter(
            workspace_id=export.workspace_id,
            project_id__in=project_ids,
            project__project_projectmember__member_id=export.initiated_by_id,
            project__project_projectmember__is_active=True,
        )
        .select_related("project", "state", "created_by", "issue_cycle__cycle")
        .only(
            "project__identifier",
            "project__name",
            "sequence_id",
            "name",
            "description_stripped",
            "state__name",
            "priority",
            "created_by__first_name",
            "created_by__last_name",
            "issue_cycle__cycle__name",
            "issue_cycle__cycle__start_date",
            "issue_cycle__cycle__end_date",
            "created_at",
            "updated_at",
            "completed_at",
            "archived_at",
        )
        .prefetch_related(
            Prefetch(
                "assignees",
                queryset=User.objects.only("first_name", "last_name").order_by(
                    "pk"
                ),
            ),
            Prefetch(
                "labels",
                queryset=Label.objects.only("name").order_by("name", "pk"),
            ),
            Prefetch(
                "issue_module",
                queryset=ModuleIssue.objects.select_related("module")
                .only(
                    "issue_id",
                    "module__name",
                    "module__start_date",
                    "module__target_date",
                )
                .order_by("module__name", "pk"),
            ),
        )
        .order_by("project__identifier", "sequence_id", "pk")
    )
    for issue in issues.iterator(chunk_size=500):
        yield serialize_issue(issue)


def full_name(user):
    return f"{user.first_name} {user.last_name}".strip() if user else ""


def date(value):
    return value.strftime("%a, %d %b %Y") if value else None


def timestamp(value):
    return value.strftime("%a, %d %b %Y %I:%M:%S %Z%z") if value else None


COLUMNS = (
    "ID",
    "Project",
    "Name",
    "Description",
    "State",
    "Priority",
    "Created By",
    "Assignee",
    "Labels",
    "Cycle Name",
    "Cycle Start Date",
    "Cycle End Date",
    "Module Name",
    "Module Start Date",
    "Module Target Date",
    "Created At",
    "Updated At",
    "Completed At",
    "Archived At",
)


def serialize_issue(issue):
    link = getattr(issue, "issue_cycle", None)
    cycle = link.cycle if link else None
    modules = [link.module for link in issue.issue_module.all()]
    return (
        f"{issue.project.identifier}-{issue.sequence_id}",
        issue.project.name,
        issue.name,
        issue.description_stripped,
        issue.state.name if issue.state else None,
        issue.priority,
        full_name(issue.created_by),
        ", ".join(
            filter(None, (full_name(user) for user in issue.assignees.all()))
        ),
        ", ".join(dict.fromkeys(label.name for label in issue.labels.all()))
        or None,
        cycle.name if cycle else None,
        date(cycle.start_date) if cycle else None,
        date(cycle.end_date) if cycle else None,
        ", ".join(m.name for m in modules) or None,
        ", ".join(date(m.start_date) or "" for m in modules) or None,
        ", ".join(date(m.target_date) or "" for m in modules) or None,
        timestamp(issue.created_at),
        timestamp(issue.updated_at),
        timestamp(issue.completed_at),
        timestamp(issue.archived_at),
    )

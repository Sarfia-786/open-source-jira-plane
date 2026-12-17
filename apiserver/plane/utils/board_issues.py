"""Use the same active issue scope for board membership, totals and lists."""

from django.db.models import (
    Count,
    FilteredRelation,
    Prefetch,
    Q,
    Subquery,
    Sum,
)
from rest_framework import serializers

from plane.db.models import CycleIssue, Issue, User


def board_metrics(relation):
    # Filter the issue join, so the link table is always joined first.
    # Counting this nullable alias keeps empty boards and skips legacy links
    # to issues that are still in Intake.
    issue_path = f"{relation}__issue"
    active = Subquery(Issue.issue_objects.order_by().values("pk"))
    metrics = {
        "active_issue": FilteredRelation(
            issue_path, condition=Q(**{f"{issue_path}__pk__in": active})
        ),
        "total_issues": Count("active_issue"),
    }
    for group in ("backlog", "unstarted", "started", "completed", "cancelled"):
        matches = Q(active_issue__state__group=group)
        metrics[f"{group}_issues"] = Count("active_issue", filter=matches)
    if relation == "issue_cycle":
        points = "active_issue__estimate_point"
        metrics["total_estimates"] = Sum(points)
        for group in ("completed", "started"):
            metrics[f"{group}_estimates"] = Sum(
                points, filter=Q(active_issue__state__group=group)
            )
    return metrics


def active_issue_ids(project_id, values):
    ids = serializers.ListField(
        child=serializers.UUIDField(), allow_empty=False
    ).run_validation(values)
    unique = set(ids)
    if Issue.issue_objects.filter(
        project_id=project_id, pk__in=unique
    ).count() != len(unique):
        raise serializers.ValidationError(
            {"issues": "Only active issues from this project can be added."}
        )
    return list(dict.fromkeys(map(str, ids)))


def active_cycle_links():
    return (
        CycleIssue.objects.filter(
            issue_id__in=Issue.issue_objects.values("pk")
        )
        .select_related("issue")
        .prefetch_related(
            Prefetch(
                "issue__assignees",
                queryset=User.objects.only("id", "avatar", "display_name"),
            )
        )
    )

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
    # Keep empty cycles/modules in the result. Filter their links once in the
    # LEFT JOIN, including old links created before Intake was isolated.
    active = Subquery(Issue.issue_objects.order_by().values("pk"))
    metrics = {
        "active_links": FilteredRelation(
            relation, condition=Q(**{f"{relation}__issue_id__in": active})
        ),
        "total_issues": Count("active_links"),
    }
    for group in ("backlog", "unstarted", "started", "completed", "cancelled"):
        matches = Q(active_links__issue__state__group=group)
        metrics[f"{group}_issues"] = Count("active_links", filter=matches)
    if relation == "issue_cycle":
        points = "active_links__issue__estimate_point"
        metrics["total_estimates"] = Sum(points)
        for group in ("completed", "started"):
            metrics[f"{group}_estimates"] = Sum(
                points, filter=Q(active_links__issue__state__group=group)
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

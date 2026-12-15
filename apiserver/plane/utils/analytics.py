"""One validated query for live charts, saved analytics and queued exports."""

from collections.abc import Mapping
from uuid import UUID

from rest_framework.exceptions import ValidationError

from plane.db.models import Issue
from plane.utils.issue_filters import issue_filters

DIMENSIONS = {
    "project_id": "Project",
    "state_id": "State name",
    "state__group": "State group",
    "labels__id": "Label",
    "assignees__id": "Assignee",
    "estimate_point": "Estimate point",
    "issue_cycle__cycle_id": "Cycle",
    "issue_module__module_id": "Module",
    "priority": "Priority",
    "start_date": "Start date",
    "target_date": "Due date",
    "created_at": "Created date",
    "completed_at": "Completed date",
}
MEASURES = {"issue_count": "Issue Count", "estimate": "Estimate"}
CHART_TYPES = ("bar", "line", "area", "pie", "donut")
ID_FILTERS = (
    "project",
    "cycle",
    "module",
    "parent",
    "state",
    "assignees",
    "created_by",
    "mentions",
    "labels",
    "subscriber",
)
VALUE_FILTERS = (
    "priority",
    "state_group",
    "estimate_point",
    "inbox_status",
    "created_at",
    "updated_at",
    "completed_at",
    "start_date",
    "target_date",
)
SCALAR_FILTERS = ("name", "type", "sub_issue", "start_target_date")


def _values(params, key):
    raw = params.getlist(key) if hasattr(params, "getlist") else params.get(key)
    items = raw if isinstance(raw, list) else [raw]
    values = []
    for item in items:
        if item is None:
            continue
        if not isinstance(item, (str, int)):
            raise ValidationError({key: "Expected a single value or a list."})
        for part in str(item).split(","):
            value = part.strip()
            if value in ("", "null"):
                continue
            try:
                if key in ID_FILTERS:
                    value = str(UUID(value))
                elif key in ("estimate_point", "inbox_status"):
                    value = str(int(value))
            except ValueError:
                raise ValidationError({key: "Invalid filter value."})
            values.append(value)
    return list(dict.fromkeys(values))


def filter_params(params):
    """Accept repeated query parameters, CSV and JSON arrays consistently."""
    result = {}
    for key in (*ID_FILTERS, *VALUE_FILTERS):
        values = _values(params, key)
        if values:
            result[key] = values
    for key in SCALAR_FILTERS:
        value = params.get(key)
        if value is None or value == "":
            continue
        if not isinstance(value, (str, bool)):
            raise ValidationError({key: "Expected a scalar value."})
        result[key] = str(value).lower() if isinstance(value, bool) else value
    return result


def chart_params(params):
    if not isinstance(params, Mapping):
        raise ValidationError({"query_dict": "Expected an analytics query."})
    query = filter_params(params)
    for key, choices in (
        ("x_axis", DIMENSIONS),
        ("y_axis", MEASURES),
        ("chart_type", CHART_TYPES),
    ):
        value = params.get(key, "bar" if key == "chart_type" else None)
        if not isinstance(value, str) or value not in choices:
            raise ValidationError({key: "Choose a valid analytics option."})
        query[key] = value
    segment = params.get("segment", params.get("group_by"))
    if segment not in (None, "", "null"):
        if (
            not isinstance(segment, str)
            or segment not in DIMENSIONS
            or segment == query["x_axis"]
        ):
            raise ValidationError(
                {"segment": "Choose a different dimension for grouping."}
            )
        query["segment"] = segment
    return query


def chart_filters(params):
    query = {
        key: ",".join(value) if isinstance(value, list) else value
        for key, value in params.items()
    }
    return issue_filters(query, "GET")


def analytics_issues(slug, user_id, params):
    # Filter in a subquery so matching multiple labels/assignees cannot multiply
    # counts or estimates. Never trust a persisted ORM lookup or a client scope.
    matching = Issue.issue_objects.filter(
        workspace__slug=slug,
        project__project_projectmember__member_id=user_id,
        project__project_projectmember__is_active=True,
        **chart_filters(params),
    )
    return Issue.objects.filter(pk__in=matching.order_by().values("pk"))

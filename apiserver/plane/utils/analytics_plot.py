from collections import Counter, defaultdict
from datetime import timedelta

from django.db.models import Count, F, Sum
from django.db.models.functions import Coalesce, TruncDate, TruncMonth
from django.utils import timezone

from plane.db.models import Issue
from plane.utils.analytics import DIMENSIONS, analytics_issues

DATE_AXES = ("created_at", "start_date", "target_date", "completed_at")
MULTI_AXES = ("assignees__id", "labels__id", "issue_module__module_id")
PRIORITIES = ("urgent", "high", "medium", "low", "none")
STATE_GROUPS = ("backlog", "unstarted", "started", "completed", "cancelled")

# The first two fields are the legacy details key and the human-readable name.
DETAILS = {
    "project_id": ("project_details", "project__name", "project__identifier"),
    "state_id": ("state_details", "state__name", "state__color"),
    "assignees__id": (
        "assignee_details",
        "assignees__display_name",
        "assignees__avatar",
        "assignees__first_name",
        "assignees__last_name",
    ),
    "labels__id": ("label_details", "labels__name", "labels__color"),
    "issue_cycle__cycle_id": ("cycle_details", "issue_cycle__cycle__name"),
    "issue_module__module_id": ("module_details", "issue_module__module__name"),
}


def _axis(field):
    return TruncMonth(field) if field in DATE_AXES else F(field)


def _key(axis, value):
    if value is not None and axis in DATE_AXES:
        return value.strftime("%Y-%m")
    return str(value)


def _aggregate(issues, x_axis, y_axis, segment):
    axes = {"dimension": _axis(x_axis)}
    if segment:
        axes["segment"] = _axis(segment)
    rows = issues.order_by().annotate(**axes)
    if y_axis == "issue_count":
        return rows.values(*axes).annotate(count=Count("pk", distinct=True))
    if "labels__id" in (x_axis, segment):
        # IssueLabel has no unique constraint. Deduplicate by issue and cell
        # so different issues with equal estimates both contribute.
        cells = defaultdict(int)
        for row in (
            rows.values_list(*axes, "pk", "estimate_point").distinct().iterator()
        ):
            cells[row[:-2]] += row[-1] or 0
        return [
            dict(zip(axes, cell), estimate=amount) for cell, amount in cells.items()
        ]
    return rows.values(*axes).annotate(estimate=Coalesce(Sum("estimate_point"), 0))


def _buckets(axis, keys, extras):
    names = {}
    colors = {}
    if axis in DETAILS:
        details_key, name_key, *_ = DETAILS[axis]
        for item in extras[details_key]:
            key = str(item[axis])
            name = item[name_key]
            if axis == "assignees__id" and not name:
                name = f"{item['assignees__first_name']} {item['assignees__last_name']}".strip()
            if axis == "project_id":
                name = f"{item['project__identifier']} · {name}"
            names[key] = name or key
            colors[key] = item.get("state__color") or item.get("labels__color")
    if "None" in keys:
        names["None"] = (
            "Unassigned"
            if axis == "assignees__id"
            else f"No {DIMENSIONS[axis].lower()}"
        )

    repeated = Counter(names.values())
    order = (
        PRIORITIES
        if axis == "priority"
        else STATE_GROUPS
        if axis == "state__group"
        else ()
    )

    def sort_key(key):
        if key in order:
            return (0, order.index(key))
        if axis == "estimate_point" and key != "None":
            return (0, int(key))
        return (1, key == "None", names.get(key, key).casefold(), key)

    buckets = []
    for key in sorted(keys, key=sort_key):
        label = names.get(key, key.capitalize())
        if repeated[label] > 1:
            label = f"{label} ({key[:8]})"
        buckets.append({"key": key, "label": label, "color": colors.get(key)})
    return buckets


def build_analytics_chart(slug, user_id, params):
    """One sparse distribution for the graph, table, saved analytics and CSV."""
    issues = analytics_issues(slug, user_id, params)
    x_axis = params["x_axis"]
    y_axis = params["y_axis"]
    segment = params.get("segment")
    measure = "count" if y_axis == "issue_count" else "estimate"
    extras = {fields[0]: [] for fields in DETAILS.values()}
    for axis in (x_axis, segment):
        if axis in DETAILS:
            key, *fields = DETAILS[axis]
            extras[key] = list(
                issues.order_by()
                .values(axis, *fields)
                .filter(**{f"{axis}__isnull": False})
                .distinct()
            )

    distribution = defaultdict(list)
    totals = defaultdict(int)
    group_keys = set()
    for row in _aggregate(issues, x_axis, y_axis, segment):
        dimension = _key(x_axis, row["dimension"])
        row["dimension"] = dimension
        if segment:
            row["segment"] = _key(segment, row["segment"])
            group_keys.add(row["segment"])
        distribution[dimension].append(row)
        totals[dimension] += row[measure]

    # Group memberships can overlap. Keep the measure column independent of
    # the number of labels, modules or assignees on each matching issue.
    if segment in MULTI_AXES:
        totals = {
            _key(x_axis, row["dimension"]): row[measure]
            for row in _aggregate(issues, x_axis, y_axis, None)
        }

    dimensions = _buckets(x_axis, distribution.keys(), extras)
    groups = _buckets(segment, group_keys, extras) if segment else []
    return {
        "chart_type": params["chart_type"],
        "total": issues.count(),
        "dimensions": dimensions,
        "groups": groups,
        "totals": totals,
        "distribution": {d["key"]: distribution[d["key"]] for d in dimensions},
        "extras": extras,
    }


def burndown_plot(queryset, slug, project_id, cycle_id=None, module_id=None):
    # Total Issues in Cycle or Module
    total_issues = queryset.total_issues

    if cycle_id:
        # Get all dates between the two dates
        date_range = [
            queryset.start_date + timedelta(days=x)
            for x in range((queryset.end_date - queryset.start_date).days + 1)
        ]

        chart_data = {str(date): 0 for date in date_range}

        completed_issues_distribution = (
            Issue.issue_objects.filter(
                workspace__slug=slug,
                project_id=project_id,
                issue_cycle__cycle_id=cycle_id,
            )
            .annotate(date=TruncDate("completed_at"))
            .values("date")
            .annotate(total_completed=Count("id"))
            .values("date", "total_completed")
            .order_by("date")
        )

    if module_id:
        # Get all dates between the two dates
        date_range = [
            queryset.start_date + timedelta(days=x)
            for x in range((queryset.target_date - queryset.start_date).days + 1)
        ]

        chart_data = {str(date): 0 for date in date_range}

        completed_issues_distribution = (
            Issue.issue_objects.filter(
                workspace__slug=slug,
                project_id=project_id,
                issue_module__module_id=module_id,
            )
            .annotate(date=TruncDate("completed_at"))
            .values("date")
            .annotate(total_completed=Count("id"))
            .values("date", "total_completed")
            .order_by("date")
        )

    for date in date_range:
        cumulative_pending_issues = total_issues
        total_completed = 0
        total_completed = sum(
            item["total_completed"]
            for item in completed_issues_distribution
            if item["date"] is not None and item["date"] <= date
        )
        cumulative_pending_issues -= total_completed
        if date > timezone.now().date():
            chart_data[str(date)] = None
        else:
            chart_data[str(date)] = cumulative_pending_issues

    return chart_data

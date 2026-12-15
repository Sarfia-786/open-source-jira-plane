"""One filter vocabulary for issue list URLs, preferences and saved views."""

import re
from collections.abc import Mapping
from datetime import date, timedelta
from uuid import UUID

from django.utils import timezone
from rest_framework.exceptions import ValidationError

# Never forward client-provided field names or lookup suffixes to the ORM.
ID_FIELDS = {
    "state": "state",
    "parent": "parent",
    "labels": "labels",
    "assignees": "assignees",
    "mentions": "issue_mention__mention_id",
    "created_by": "created_by",
    "project": "project",
    "cycle": "issue_cycle__cycle_id",
    "module": "issue_module__module_id",
    "subscriber": "issue_subscribers__subscriber_id",
}
DATE_FIELDS = {
    "start_date": "start_date",
    "target_date": "target_date",
    "created_at": "created_at__date",
    "updated_at": "updated_at__date",
    "completed_at": "completed_at__date",
}
NUMBER_FIELDS = {
    "estimate_point": "estimate_point",
    "inbox_status": "issue_inbox__status",
}
CHOICES = {
    "state_group": ("backlog", "unstarted", "started", "completed", "cancelled"),
    "priority": ("urgent", "high", "medium", "low", "none"),
    "type": ("all", "backlog", "active"),
}
FLAGS = ("sub_issue", "start_target_date")
SCALARS = ("name", "type", *FLAGS)
FIELDS = (*ID_FIELDS, *DATE_FIELDS, *NUMBER_FIELDS, *CHOICES, *FLAGS, "name")


def date_bound(token, today):
    """Resolve an inclusive bound without changing the saved token."""
    parts = token.split(";")
    if len(parts) == 1:
        return "exact", date.fromisoformat(token)
    if parts[1] not in ("after", "before"):
        raise ValueError
    lookup = "gte" if parts[1] == "after" else "lte"
    if len(parts) == 2:
        return lookup, date.fromisoformat(parts[0])
    if len(parts) != 3 or parts[2] not in ("fromnow", "ago"):
        raise ValueError
    match = re.fullmatch(r"(\d+)_(weeks|months)", parts[0])
    if not match:
        raise ValueError
    # Retain Plane's existing 30-day month convention.
    delta = timedelta(days=int(match[1]) * (7 if match[2] == "weeks" else 30))
    return lookup, today + delta if parts[2] == "fromnow" else today - delta


def _value(key, value):
    if key in ID_FIELDS:
        return str(UUID(value))
    if key in NUMBER_FIELDS:
        number = int(value)
        if not -(2**31) <= number < 2**31:
            raise ValueError
        return number
    if key in FLAGS:
        if value.lower() not in ("true", "false", "1", "0"):
            raise ValueError
        return value.lower() in ("true", "1")
    if key in CHOICES and value not in CHOICES[key]:
        raise ValueError
    if key in DATE_FIELDS:
        date_bound(value, timezone.localdate())
    return value


def normalize_filters(params):
    """Collapse repeated parameters, CSV and JSON arrays to the same JSON preset."""
    if not isinstance(params, Mapping):
        raise ValidationError({"filters": "Expected an object."})
    result = {}
    for key in FIELDS:
        if key not in params:
            continue
        raw = params.getlist(key) if hasattr(params, "getlist") else params[key]
        items = raw if isinstance(raw, (list, tuple)) else [raw]
        values = []
        try:
            for item in items:
                if item is None:
                    continue
                if not isinstance(item, (str, int, UUID)):
                    raise ValueError
                parts = [str(item)] if key == "name" else str(item).split(",")
                for part in parts:
                    token = part.strip()
                    if token and token != "null":
                        values.append(_value(key, token))
        except (ValueError, OverflowError):
            raise ValidationError({key: "Invalid filter value."})
        if values:
            result[key] = values[-1] if key in SCALARS else list(dict.fromkeys(values))
    return result


def compile_filters(preset):
    """OR choices in a field and AND fields, including inclusive date bounds."""
    query = {}
    for key, path in {**ID_FIELDS, **NUMBER_FIELDS, "priority": "priority"}.items():
        if key in preset:
            query[f"{path}__in"] = preset[key]
    if "name" in preset:
        query["name__icontains"] = preset["name"]
    if preset.get("sub_issue") is False:
        query["parent__isnull"] = True
    if preset.get("start_target_date"):
        query.update(start_date__isnull=False, target_date__isnull=False)

    groups = preset.get("state_group")
    allowed = {"active": ["unstarted", "started"], "backlog": ["backlog"]}.get(
        preset.get("type")
    )
    if allowed:
        groups = [group for group in allowed if groups is None or group in groups]
    if groups is not None:
        query["state__group__in"] = groups

    today = timezone.localdate()
    for key, path in DATE_FIELDS.items():
        for token in preset.get(key, []):
            operator, bound = date_bound(token, today)
            # Keep the tightest bound, independent of query parameter order.
            if operator in ("gte", "exact"):
                field = f"{path}__gte"
                query[field] = max(query.get(field, ""), bound.isoformat())
            if operator in ("lte", "exact"):
                field = f"{path}__lte"
                query[field] = min(
                    query.get(field, bound.isoformat()), bound.isoformat()
                )
    return query


def issue_filters(query_params, method=None):
    # Retain the call signature used by the app, analytics and public spaces.
    return compile_filters(normalize_filters(query_params))

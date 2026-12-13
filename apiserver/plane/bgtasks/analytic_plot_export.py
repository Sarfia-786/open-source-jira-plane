import csv
import io

from celery import shared_task
from django.core.mail import EmailMultiAlternatives, get_connection
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.html import strip_tags

from plane.app.permissions.workspace import Admin, Owner
from plane.db.models import WorkspaceMember
from plane.license.utils.instance_value import get_email_configuration
from plane.utils.analytics import DIMENSIONS, MEASURES, chart_params
from plane.utils.analytics_plot import build_analytics_chart


def _safe_label(label):
    # Quoting alone does not stop spreadsheets from evaluating user-entered names.
    if label.lstrip().startswith(("=", "+", "-", "@")) or label.startswith(
        ("\t", "\r", "\n")
    ):
        return "'" + label
    return label


def analytics_csv(chart, params):
    output = io.StringIO(newline="")
    writer = csv.writer(output, quoting=csv.QUOTE_ALL)
    measure = "count" if params["y_axis"] == "issue_count" else "estimate"
    groups = chart["groups"]
    writer.writerow(
        [
            DIMENSIONS[params["x_axis"]],
            MEASURES[params["y_axis"]],
            *(_safe_label(group["label"]) for group in groups),
        ]
    )
    for dimension in chart["dimensions"]:
        key = dimension["key"]
        cells = {row.get("segment"): row[measure] for row in chart["distribution"][key]}
        writer.writerow(
            [
                _safe_label(dimension["label"]),
                chart["totals"][key],
                *(cells.get(group["key"], 0) for group in groups),
            ]
        )
    return output.getvalue()


def send_export_email(email, slug, report):
    host, username, password, port, tls, sender = get_email_configuration()
    connection = get_connection(
        host=host,
        port=int(port),
        username=username,
        password=password,
        use_tls=tls == "1",
    )
    html = render_to_string("emails/exports/analytics.html", {})
    message = EmailMultiAlternatives(
        subject="Your analytics export is ready",
        body=strip_tags(html),
        from_email=sender,
        to=[email],
        connection=connection,
    )
    message.attach_alternative(html, "text/html")
    message.attach(f"{slug}-analytics.csv", report, "text/csv")
    if not message.send(fail_silently=False):
        raise RuntimeError("The mail backend did not send the analytics report.")


@shared_task
def analytic_export_task(email=None, data=None, slug=None, *, user_id=None):
    # Older queued jobs identify the requester by email. Never use an arbitrary
    # recipient from a chart payload or send after access has been revoked.
    members = WorkspaceMember.objects.filter(
        workspace__slug=slug,
        role__in=(Owner, Admin),
        is_active=True,
        member__is_active=True,
    ).select_related("member")
    if user_id:
        membership = members.filter(member_id=user_id).first()
    elif email:
        membership = members.filter(member__email=email).first()
    else:
        return
    if not membership:
        return

    user = membership.member
    with timezone.override(user.user_timezone):
        params = chart_params(data)
        chart = build_analytics_chart(slug, user.id, params)
        send_export_email(user.email, slug, analytics_csv(chart, params))

"""Shared Intake writes for project, v1 and published-board submissions."""

import json
from functools import partial

from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError

from plane.app.permissions.project import WRITERS
from plane.app.serializers import IssueCreateSerializer, IssueSerializer
from plane.bgtasks.issue_activites_task import issue_activity
from plane.db.models import (
    Inbox,
    InboxIssue,
    Issue,
    ProjectMember,
    State,
    WorkspaceMember,
)

Status = InboxIssue.Status


class Submission(serializers.ModelSerializer):
    class Meta:
        model = Issue
        fields = ("name", "priority", "description", "description_html")


class Decision(serializers.ModelSerializer):
    duplicate_to = serializers.UUIDField(required=False, allow_null=True)

    class Meta:
        model = InboxIssue
        fields = (
            "status",
            "snoozed_till",
            "duplicate_to",
            "source",
            "external_source",
            "external_id",
        )

    def validate(self, attrs):
        if "status" not in attrs:
            if {"duplicate_to", "snoozed_till"} & attrs.keys():
                raise ValidationError(
                    {"status": "Specify an Intake decision."}
                )
            return attrs

        status = attrs["status"]
        until = attrs.get("snoozed_till")
        if status == Status.SNOOZED and (not until or until <= timezone.now()):
            raise ValidationError({"snoozed_till": "Choose a future time."})
        attrs["snoozed_till"] = until if status == Status.SNOOZED else None
        target = None
        if status == Status.DUPLICATE:
            target = (
                Issue.issue_objects.filter(
                    project_id=self.instance.project_id,
                    pk=attrs.get("duplicate_to"),
                )
                .exclude(pk=self.instance.issue_id)
                .first()
            )
            if not target:
                raise ValidationError(
                    {
                        "duplicate_to": "Choose another active issue in this project."
                    }
                )
        attrs["duplicate_to"] = target
        return attrs


def record_activity(request, issue, data, previous=None, notify=False):
    # Workers must see the final state and its inbox link together.
    transaction.on_commit(
        partial(
            issue_activity.delay,
            type="issue.activity.created"
            if previous is None
            else "issue.activity.updated",
            requested_data=json.dumps(data, cls=DjangoJSONEncoder),
            current_instance=previous,
            actor_id=str(request.user.id),
            issue_id=str(issue.pk),
            project_id=str(issue.project_id),
            epoch=int(timezone.now().timestamp()),
            notification=notify,
            origin=request.META.get("HTTP_ORIGIN"),
        )
    )


@transaction.atomic
def submit(request, inbox, *, notify=False):
    data = Submission(data=request.data.get("issue", {}))
    data.is_valid(raise_exception=True)
    inbox = get_object_or_404(Inbox.objects.select_for_update(), pk=inbox.pk)
    fields = {
        "priority": "low",
        "description": {},
        "description_html": "<p></p>",
    }
    fields.update(data.validated_data)
    issue = Issue.objects.create(
        project_id=inbox.project_id,
        state=State.triage(inbox.project_id),
        **fields,
    )
    entry = InboxIssue.objects.create(
        inbox=inbox,
        project_id=inbox.project_id,
        issue=issue,
        source=request.data.get("source", "in-app"),
    )
    record_activity(request, issue, request.data, notify=notify)
    return entry


def locked_entry(inbox, **lookup):
    return get_object_or_404(
        InboxIssue.objects.select_for_update(
            of=("self", "issue")
        ).select_related("issue"),
        inbox=inbox,
        project_id=inbox.project_id,
        issue__project_id=inbox.project_id,
        **lookup,
    )


def submission_edits(data):
    return {
        key: value
        for key, value in data.items()
        if key in ("name", "description_html", "description")
    }


def can_triage(user, entry):
    member = get_object_or_404(
        ProjectMember,
        project_id=entry.project_id,
        workspace_id=entry.workspace_id,
        member=user,
        is_active=True,
    )
    # Intake also allows submitters to clarify their own requests. Decisions
    # require the same write access as an ordinary project issue.
    if member.role in WRITERS and WorkspaceMember.objects.filter(
        workspace_id=entry.workspace_id,
        member=user,
        is_active=True,
        role__in=WRITERS,
    ).exists():
        return True
    if entry.created_by_id != user.id:
        raise PermissionDenied(
            "Only the submitter or project members may edit this request."
        )
    return False


def destination(entry, status):
    if status != Status.ACCEPTED:
        return State.triage(entry.project_id)
    if (
        entry.status == Status.ACCEPTED
        and entry.issue.state_id
        and entry.issue.state.name != "Triage"
    ):
        return entry.issue.state
    # Also handle older declined/duplicate entries stored in Cancelled.
    state = (
        State.objects.filter(project_id=entry.project_id)
        .exclude(name="Triage")
        .order_by("-default", "sequence", "pk")
        .first()
    )
    if state is None:
        raise ValidationError(
            {"status": "Set up a project state before accepting requests."}
        )
    return state


@transaction.atomic
def update(request, inbox, issue_id, *, versioned=False):
    entry = locked_entry(inbox, issue_id=issue_id)
    issue = entry.issue
    member = can_triage(request.user, entry)
    data = request.data.get("issue", {})
    if not isinstance(data, dict) or "inbox" in request.data:
        raise ValidationError("Cannot change the issue or inbox link.")
    if not member:
        if request.data.keys() - {"issue"}:
            raise PermissionDenied("Only project members may triage requests.")
        data = submission_edits(data)

    decision = Decision(entry, data=request.data, partial=True)
    decision.is_valid(raise_exception=True)
    status = decision.validated_data.get("status", entry.status)
    if status != Status.ACCEPTED and {"state", "state_id"} & data.keys():
        raise ValidationError(
            {"state": "Accept the request before changing its state."}
        )

    previous = json.dumps(IssueSerializer(issue).data, cls=DjangoJSONEncoder)
    changes = dict(data)
    if data:
        writer = IssueCreateSerializer
        if versioned:
            from plane.api.serializers import IssueSerializer as writer

        serializer = writer(
            issue,
            data=data,
            partial=True,
            context={
                "project_id": entry.project_id,
                "workspace_id": entry.workspace_id,
            },
        )
        serializer.is_valid(raise_exception=True)
        state = serializer.validated_data.get("state")
        if state and state.project_id != entry.project_id:
            raise ValidationError({"state": "Choose a state in this project."})
        serializer.save()

    if "status" in decision.validated_data:
        state = destination(entry, status)
        if issue.state_id != state.id:
            issue.state = state
            issue.save()
            changes["state_id"] = str(state.pk)
    if decision.validated_data:
        decision.save()
    if changes:
        record_activity(
            request, issue, changes, previous, notify=not versioned
        )
    return entry


@transaction.atomic
def remove(request, inbox, *, public=False, **lookup):
    entry = locked_entry(inbox, **lookup)
    if public:
        if (
            not request.user.is_authenticated
            or entry.created_by_id != request.user.id
        ):
            raise PermissionDenied(
                "Only the submitter may withdraw a request."
            )
    else:
        can_triage(request.user, entry)
    # Removing only the link would silently promote an unaccepted request.
    if entry.status == Status.ACCEPTED:
        entry.delete()
    else:
        entry.issue.delete()

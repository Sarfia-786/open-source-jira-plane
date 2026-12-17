# Python imports
import json

from django.core.serializers.json import DjangoJSONEncoder

# Django import
from django.db import transaction
from django.db.models import F, Func, OuterRef, Prefetch
from django.shortcuts import get_object_or_404

# Third party imports
from rest_framework import status
from rest_framework.response import Response

from plane.app.serializers import (
    InboxIssueSerializer,
    IssueCreateSerializer,
    IssueSerializer,
    IssueStateInboxSerializer,
)
from plane.app.views.intake import operations
from plane.db.models import (
    InboxIssue,
    Issue,
    IssueAttachment,
    IssueLink,
    ProjectDeployBoard,
)
from plane.utils.issue_filters import issue_filters

# Module imports
from .base import BaseViewSet


class InboxIssuePublicViewSet(BaseViewSet):
    serializer_class = InboxIssueSerializer
    model = InboxIssue

    filterset_fields = ("status",)

    def published_inbox(self):
        board = get_object_or_404(
            ProjectDeployBoard.objects.select_related("inbox"),
            workspace__slug=self.kwargs["slug"],
            project_id=self.kwargs["project_id"],
            inbox_id=self.kwargs["inbox_id"],
            inbox__project_id=self.kwargs["project_id"],
        )
        return board.inbox

    def get_queryset(self):
        return InboxIssue.objects.filter(
            inbox=self.published_inbox(),
            project_id=self.kwargs["project_id"],
            workspace__slug=self.kwargs["slug"],
        )

    def list(self, request, slug, project_id, inbox_id):
        self.published_inbox()
        filters = issue_filters(request.query_params, "GET")
        issues = (
            Issue.objects.filter(
                issue_inbox__inbox_id=inbox_id,
                workspace__slug=slug,
                project_id=project_id,
            )
            .filter(**filters)
            .annotate(bridge_id=F("issue_inbox__id"))
            .select_related("workspace", "project", "state", "parent")
            .prefetch_related("assignees", "labels")
            .order_by("issue_inbox__snoozed_till", "issue_inbox__status")
            .annotate(
                sub_issues_count=Issue.issue_objects.filter(
                    parent=OuterRef("id")
                )
                .order_by()
                .annotate(count=Func(F("id"), function="Count"))
                .values("count")
            )
            .annotate(
                link_count=IssueLink.objects.filter(issue=OuterRef("id"))
                .order_by()
                .annotate(count=Func(F("id"), function="Count"))
                .values("count")
            )
            .annotate(
                attachment_count=IssueAttachment.objects.filter(
                    issue=OuterRef("id")
                )
                .order_by()
                .annotate(count=Func(F("id"), function="Count"))
                .values("count")
            )
            .prefetch_related(
                Prefetch(
                    "issue_inbox",
                    queryset=InboxIssue.objects.filter(inbox_id=inbox_id).only(
                        "issue_id",
                        "status",
                        "duplicate_to",
                        "snoozed_till",
                        "source",
                    ),
                )
            )
        )
        issues_data = IssueStateInboxSerializer(issues, many=True).data
        return Response(
            issues_data,
            status=status.HTTP_200_OK,
        )

    def create(self, request, slug, project_id, inbox_id):
        entry = operations.submit(request, self.published_inbox())
        return Response(IssueStateInboxSerializer(entry.issue).data)

    @transaction.atomic
    def partial_update(self, request, slug, project_id, inbox_id, pk):
        entry = operations.locked_entry(self.published_inbox(), pk=pk)
        if entry.created_by_id != request.user.id:
            return Response(
                {"error": "You cannot edit inbox issues"},
                status=status.HTTP_403_FORBIDDEN,
            )
        data = request.data.get("issue", {})
        if not isinstance(data, dict) or "status" in request.data:
            return Response({"error": "Invalid submission edit."}, status=400)

        fields = operations.submission_edits(data)
        writer = IssueCreateSerializer(entry.issue, data=fields, partial=True)
        writer.is_valid(raise_exception=True)
        previous = json.dumps(
            IssueSerializer(entry.issue).data, cls=DjangoJSONEncoder
        )
        writer.save()
        operations.record_activity(request, entry.issue, fields, previous)
        return Response(writer.data)

    def retrieve(self, request, slug, project_id, inbox_id, pk):
        entry = get_object_or_404(self.get_queryset(), pk=pk)
        return Response(IssueStateInboxSerializer(entry.issue).data)

    def destroy(self, request, slug, project_id, inbox_id, pk):
        operations.remove(request, self.published_inbox(), pk=pk, public=True)
        return Response(status=status.HTTP_204_NO_CONTENT)

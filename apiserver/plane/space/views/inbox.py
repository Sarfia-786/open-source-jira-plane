# Python imports
import json

# Django import
from django.utils import timezone
from django.db.models import OuterRef, Func, F, Prefetch
from django.core.serializers.json import DjangoJSONEncoder

# Third party imports
from rest_framework import status
from rest_framework.response import Response

# Module imports
from .base import BaseViewSet
from plane.db.models import (
    InboxIssue,
    Issue,
    IssueLink,
    IssueAttachment,
    ProjectDeployBoard,
)
from plane.app.serializers import (
    IssueSerializer,
    InboxIssueSerializer,
    IssueCreateSerializer,
    IssueStateInboxSerializer,
)
from plane.app.views.intake import operations
from django.shortcuts import get_object_or_404
from plane.utils.issue_filters import issue_filters
from plane.bgtasks.issue_activites_task import issue_activity


class InboxIssuePublicViewSet(BaseViewSet):
    serializer_class = InboxIssueSerializer
    model = InboxIssue

    filterset_fields = [
        "status",
    ]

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
            inbox=self.published_inbox(), project_id=self.kwargs["project_id"],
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
                        "issue_id", "status", "duplicate_to", "snoozed_till", "source"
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

    def partial_update(self, request, slug, project_id, inbox_id, pk):
        inbox_issue = get_object_or_404(self.get_queryset(), pk=pk)
        # Get the project member
        if str(inbox_issue.created_by_id) != str(request.user.id):
            return Response(
                {"error": "You cannot edit inbox issues"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Get issue data
        issue_data = request.data.get("issue", {})
        if not isinstance(issue_data, dict) or "status" in request.data:
            return Response({"error": "Invalid submission edit."}, status=400)

        issue = Issue.objects.get(
            pk=inbox_issue.issue_id,
            workspace__slug=slug,
            project_id=project_id,
        )
        # viewers and guests since only viewers and guests
        issue_data = {
            "name": issue_data.get("name", issue.name),
            "description_html": issue_data.get(
                "description_html", issue.description_html
            ),
            "description": issue_data.get("description", issue.description),
        }

        issue_serializer = IssueCreateSerializer(
            issue, data=issue_data, partial=True
        )

        if issue_serializer.is_valid():
            current_instance = issue
            # Log all the updates
            requested_data = json.dumps(issue_data, cls=DjangoJSONEncoder)
            if issue is not None:
                issue_activity.delay(
                    type="issue.activity.updated",
                    requested_data=requested_data,
                    actor_id=str(request.user.id),
                    issue_id=str(issue.id),
                    project_id=str(project_id),
                    current_instance=json.dumps(
                        IssueSerializer(current_instance).data,
                        cls=DjangoJSONEncoder,
                    ),
                    epoch=int(timezone.now().timestamp()),
                )
            issue_serializer.save()
            return Response(issue_serializer.data, status=status.HTTP_200_OK)
        return Response(
            issue_serializer.errors, status=status.HTTP_400_BAD_REQUEST
        )

    def retrieve(self, request, slug, project_id, inbox_id, pk):
        entry = get_object_or_404(self.get_queryset(), pk=pk)
        return Response(IssueStateInboxSerializer(entry.issue).data)

    def destroy(self, request, slug, project_id, inbox_id, pk):
        operations.remove(request, self.published_inbox(), pk=pk, public=True)
        return Response(status=status.HTTP_204_NO_CONTENT)

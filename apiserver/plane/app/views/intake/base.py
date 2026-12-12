from django.db import transaction
from django.db.models import Count, F, Func, OuterRef, Prefetch, Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response

from plane.app.permissions import ProjectBasePermission, ProjectLitePermission
from plane.app.serializers import (
    InboxIssueSerializer,
    InboxSerializer,
    IssueSerializer,
)
from plane.db.models import (
    Inbox,
    InboxIssue,
    Issue,
    IssueAttachment,
    IssueLink,
)
from plane.utils.issue_filters import issue_filters

from ..base import BaseViewSet
from . import operations


class InboxViewSet(BaseViewSet):
    permission_classes = (ProjectBasePermission,)

    serializer_class = InboxSerializer
    model = Inbox

    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .filter(
                workspace__slug=self.kwargs.get("slug"),
                project_id=self.kwargs.get("project_id"),
            )
            .annotate(
                pending_issue_count=Count(
                    "issue_inbox",
                    filter=Q(issue_inbox__status=InboxIssue.Status.PENDING),
                )
            )
            .select_related("workspace", "project")
        )

    def perform_create(self, serializer):
        serializer.save(project_id=self.kwargs.get("project_id"))

    @transaction.atomic
    def destroy(self, request, slug, project_id, pk):
        inbox = Inbox.objects.select_for_update().get(
            workspace__slug=slug, project_id=project_id, pk=pk
        )
        # Handle default inbox delete
        if inbox.is_default:
            return Response(
                {"error": "You cannot delete the default inbox"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if inbox.issue_inbox.exclude(
            status=InboxIssue.Status.ACCEPTED
        ).exists():
            return Response(
                {
                    "error": "Resolve or remove outstanding Intake requests first."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        inbox.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class InboxIssueViewSet(BaseViewSet):
    permission_classes = (ProjectLitePermission,)

    serializer_class = InboxIssueSerializer
    model = InboxIssue

    filterset_fields = ("status",)

    def get_queryset(self):
        return (
            Issue.objects.filter(
                project_id=self.kwargs.get("project_id"),
                workspace__slug=self.kwargs.get("slug"),
                issue_inbox__inbox_id=self.kwargs.get("inbox_id"),
            )
            .select_related("workspace", "project", "state", "parent")
            .prefetch_related("assignees", "labels", "issue_module__module")
            .prefetch_related(
                Prefetch(
                    "issue_inbox",
                    queryset=InboxIssue.objects.filter(
                        inbox_id=self.kwargs["inbox_id"]
                    ).only(
                        "issue_id",
                        "status",
                        "duplicate_to",
                        "snoozed_till",
                        "source",
                    ),
                )
            )
            .annotate(cycle_id=F("issue_cycle__cycle_id"))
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
            .annotate(
                sub_issues_count=Issue.issue_objects.filter(
                    parent=OuterRef("id")
                )
                .order_by()
                .annotate(count=Func(F("id"), function="Count"))
                .values("count")
            )
        ).distinct()

    def list(self, request, slug, project_id, inbox_id):
        filters = issue_filters(request.query_params, "GET")
        issue_queryset = (
            self.get_queryset()
            .filter(**filters)
            .order_by("issue_inbox__snoozed_till", "issue_inbox__status")
        )
        issues_data = IssueSerializer(
            issue_queryset, expand=self.expand, many=True
        ).data
        return Response(
            issues_data,
            status=status.HTTP_200_OK,
        )

    def get_inbox(self):
        return get_object_or_404(
            Inbox,
            pk=self.kwargs["inbox_id"],
            project_id=self.kwargs["project_id"],
            workspace__slug=self.kwargs["slug"],
        )

    def issue_response(self, issue_id):
        issue = get_object_or_404(self.get_queryset(), pk=issue_id)
        return Response(IssueSerializer(issue, expand=self.expand).data)

    def create(self, request, slug, project_id, inbox_id):
        entry = operations.submit(request, self.get_inbox(), notify=True)
        return self.issue_response(entry.issue_id)

    def partial_update(self, request, slug, project_id, inbox_id, issue_id):
        operations.update(request, self.get_inbox(), issue_id)
        return self.issue_response(issue_id)

    def retrieve(self, request, slug, project_id, inbox_id, issue_id):
        return self.issue_response(issue_id)

    def destroy(self, request, slug, project_id, inbox_id, issue_id):
        operations.remove(request, self.get_inbox(), issue_id=issue_id)
        return Response(status=status.HTTP_204_NO_CONTENT)

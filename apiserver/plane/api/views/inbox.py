from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from plane.api.serializers import InboxIssueSerializer
from plane.app.permissions import ProjectLitePermission
from plane.app.views.intake import operations
from plane.db.models import Inbox, InboxIssue

from .base import BaseAPIView


class InboxIssueAPIEndpoint(BaseAPIView):
    """
    This viewset automatically provides `list`, `create`, `retrieve`,
    `update` and `destroy` actions related to inbox issues.

    """

    permission_classes = (ProjectLitePermission,)

    serializer_class = InboxIssueSerializer
    model = InboxIssue

    filterset_fields = ("status",)

    def get_inbox(self):
        inbox = (
            Inbox.objects.filter(
                workspace__slug=self.kwargs["slug"],
                project_id=self.kwargs["project_id"],
                project__inbox_view=True,
            )
            .order_by("-is_default", "name")
            .first()
        )
        if inbox is None:
            raise ValidationError(
                {"error": "Inbox is not enabled for this project."}
            )
        return inbox

    def get_queryset(self):
        return (
            InboxIssue.objects.filter(
                inbox=self.get_inbox(),
                project_id=self.kwargs["project_id"],
                workspace__slug=self.kwargs["slug"],
            )
            .select_related("issue", "workspace", "project")
            .order_by(self.kwargs.get("order_by", "-created_at"))
        )

    def get(self, request, slug, project_id, issue_id=None):
        if issue_id:
            inbox_issue_queryset = get_object_or_404(
                self.get_queryset(), issue_id=issue_id
            )
            inbox_issue_data = InboxIssueSerializer(
                inbox_issue_queryset,
                fields=self.fields,
                expand=self.expand,
            ).data
            return Response(
                inbox_issue_data,
                status=status.HTTP_200_OK,
            )
        issue_queryset = self.get_queryset()
        return self.paginate(
            request=request,
            queryset=(issue_queryset),
            on_results=lambda inbox_issues: (
                InboxIssueSerializer(
                    inbox_issues,
                    many=True,
                    fields=self.fields,
                    expand=self.expand,
                ).data
            ),
        )

    def post(self, request, slug, project_id):
        entry = operations.submit(request, self.get_inbox())
        return Response(InboxIssueSerializer(entry).data)

    def patch(self, request, slug, project_id, issue_id):
        entry = operations.update(
            request, self.get_inbox(), issue_id, versioned=True
        )
        return Response(InboxIssueSerializer(entry).data)

    def delete(self, request, slug, project_id, issue_id):
        operations.remove(request, self.get_inbox(), issue_id=issue_id)
        return Response(status=status.HTTP_204_NO_CONTENT)

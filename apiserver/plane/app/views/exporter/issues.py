from django.db import transaction
from kombu.exceptions import OperationalError
from rest_framework import status
from rest_framework.response import Response

from plane.app.permissions import WorkSpaceAdminPermission
from plane.app.serializers.exporter import (
    ExporterHistorySerializer,
    IssueExportRequestSerializer,
)
from plane.app.views.base import BaseAPIView
from plane.bgtasks.export_task import issue_export_task
from plane.db.models import ExporterHistory, ProjectMember, Workspace


class ExportIssuesEndpoint(BaseAPIView):
    permission_classes = [
        WorkSpaceAdminPermission,
    ]
    model = ExporterHistory
    serializer_class = ExporterHistorySerializer

    def post(self, request, slug):
        form = IssueExportRequestSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        workspace = Workspace.objects.get(slug=slug)
        projects = ProjectMember.objects.filter(
            workspace=workspace, member=request.user, is_active=True
        )
        selected = form.validated_data["project"]
        if selected:
            projects = projects.filter(project_id__in=selected)
        project_ids = [
            str(pk) for pk in projects.values_list("project_id", flat=True)
        ]
        if selected and len(set(selected)) != len(project_ids):
            return Response(
                {"error": "Unknown or inaccessible project."}, status=400
            )

        exporter = ExporterHistory.objects.create(
            workspace=workspace,
            project=project_ids,
            initiated_by=request.user,
            provider=form.validated_data["provider"],
        )

        def enqueue():
            try:
                issue_export_task.delay(
                    provider=exporter.provider,
                    workspace_id=workspace.id,
                    project_ids=project_ids,
                    token_id=exporter.token,
                    multiple=form.validated_data["multiple"],
                    slug=slug,
                )
            except OperationalError:
                exporter.reason = "The export queue is unavailable."
                ExporterHistory.objects.filter(
                    pk=exporter.pk, status="queued"
                ).update(status="failed", reason=exporter.reason)

        transaction.on_commit(enqueue)
        if exporter.reason:
            return Response(
                {"error": exporter.reason},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(
            {
                "id": exporter.pk,
                "message": "Once the export is ready you will be able to download it",
            }
        )

    def get(self, request, slug):
        exporter_history = ExporterHistory.objects.filter(
            workspace__slug=slug
        ).select_related("workspace", "initiated_by")

        if request.GET.get("per_page", False) and request.GET.get(
            "cursor", False
        ):
            return self.paginate(
                request=request,
                queryset=exporter_history,
                on_results=lambda exporter_history: ExporterHistorySerializer(
                    exporter_history, many=True
                ).data,
            )
        else:
            return Response(
                {"error": "per_page and cursor are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

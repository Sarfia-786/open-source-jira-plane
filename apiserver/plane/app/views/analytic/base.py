from kombu.exceptions import OperationalError
from rest_framework import status
from rest_framework.response import Response

from plane.app.permissions import WorkSpaceAdminPermission
from plane.app.views.base import BaseAPIView
from plane.bgtasks.analytic_plot_export import analytic_export_task
from plane.utils.analytics import chart_params
from plane.utils.analytics_plot import build_analytics_chart


class AnalyticsEndpoint(BaseAPIView):
    permission_classes = [WorkSpaceAdminPermission]

    def get(self, request, slug):
        return Response(
            build_analytics_chart(slug, request.user.id, chart_params(request.GET))
        )


class ExportAnalyticsEndpoint(BaseAPIView):
    permission_classes = [WorkSpaceAdminPermission]

    def post(self, request, slug):
        params = chart_params(request.data)
        try:
            job = analytic_export_task.delay(
                slug=slug, user_id=str(request.user.id), data=params
            )
        except OperationalError:
            return Response(
                {"error": "Could not queue the report. Try again later."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(
            {
                "message": f"Export queued. The CSV will be emailed to {request.user.email}.",
                "task_id": job.id,
            },
            status=status.HTTP_202_ACCEPTED,
        )

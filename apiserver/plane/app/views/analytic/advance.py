from django.shortcuts import get_object_or_404
from rest_framework.response import Response

from plane.app.permissions import WorkSpaceAdminPermission
from plane.app.serializers import AnalyticViewSerializer
from plane.app.views.base import BaseAPIView, BaseViewSet
from plane.db.models import AnalyticView, Workspace
from plane.utils.analytics import chart_params
from plane.utils.analytics_plot import build_analytics_chart


class AnalyticViewViewset(BaseViewSet):
    permission_classes = [WorkSpaceAdminPermission]
    model = AnalyticView
    serializer_class = AnalyticViewSerializer

    def perform_create(self, serializer):
        workspace = get_object_or_404(Workspace, slug=self.kwargs["slug"])
        serializer.save(workspace=workspace)

    def get_queryset(self):
        return super().get_queryset().filter(workspace__slug=self.kwargs["slug"])


class SavedAnalyticEndpoint(BaseAPIView):
    permission_classes = [WorkSpaceAdminPermission]

    def get(self, request, slug, analytic_id):
        view = get_object_or_404(AnalyticView, pk=analytic_id, workspace__slug=slug)
        params = chart_params(view.query_dict)
        if "segment" in request.GET:
            params = chart_params({**params, "segment": request.GET["segment"]})
        return Response(build_analytics_chart(slug, request.user.id, params))

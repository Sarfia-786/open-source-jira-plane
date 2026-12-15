from functools import cached_property

from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from plane.app.permissions.project import WRITERS
from plane.app.views.base import BaseAPIView, BaseViewSet
from plane.db.models import HomePreference, Issue, Project, WorkspaceMember

WIDGETS = ("quick-links", "recent-visits", "stickies", "drafts", "overview")


class HomeSettingsSerializer(serializers.Serializer):
    widgets = serializers.ListField(
        child=serializers.ChoiceField(choices=WIDGETS), max_length=len(WIDGETS)
    )

    def validate_widgets(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError("Each widget can appear only once.")
        return value


class HomeMemberMixin:
    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        try:
            self.membership = WorkspaceMember.objects.get(
                workspace__slug=self.workspace_slug,
                member=request.user,
                is_active=True,
            )
        except WorkspaceMember.DoesNotExist:
            raise PermissionDenied("Active workspace membership is required.")

    @cached_property
    def projects(self):
        return Project.objects.filter(
            workspace_id=self.membership.workspace_id,
            project_projectmember__member=self.request.user,
            project_projectmember__is_active=True,
        )

    @cached_property
    def writable_projects(self):
        # Match ProjectEntityPermission when workspace access changes first.
        if self.membership.role not in WRITERS:
            return Project.objects.none()
        # Keep the role check on the same membership join as the user check.
        return Project.objects.filter(
            workspace_id=self.membership.workspace_id,
            project_projectmember__member=self.request.user,
            project_projectmember__is_active=True,
            project_projectmember__role__in=WRITERS,
        )


class HomeItemViewSet(HomeMemberMixin, BaseViewSet):
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    lookup_value_regex = "[0-9a-fA-F-]{36}"

    def get_queryset(self):
        return super().get_queryset().filter(membership=self.membership)

    def perform_create(self, serializer):
        serializer.save(membership=self.membership)


class HomeEndpoint(HomeMemberMixin, BaseAPIView):
    def get(self, request, slug):
        widgets = (
            HomePreference.objects.filter(membership=self.membership)
            .values_list("widgets", flat=True)
            .first()
        )
        # Project drafts remain in their existing editor. Only expose the
        # caller's own saved items in projects they can still access.
        project_drafts = (
            Issue.objects.filter(
                workspace_id=self.membership.workspace_id,
                project__in=self.projects,
                created_by=request.user,
                is_draft=True,
                archived_at__isnull=True,
            )
            .order_by("-updated_at")
            .values("id", "name", "project_id", "project__identifier")[:10]
        )
        return Response(
            {
                "widgets": list(WIDGETS) if widgets is None else widgets,
                "projects": list(
                    self.writable_projects.order_by("name").values(
                        "id", "identifier", "name"
                    )
                ),
                "project_drafts": list(project_drafts),
            }
        )

    def patch(self, request, slug):
        serializer = HomeSettingsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        HomePreference.objects.update_or_create(
            membership=self.membership, defaults=serializer.validated_data
        )
        return Response(serializer.data)

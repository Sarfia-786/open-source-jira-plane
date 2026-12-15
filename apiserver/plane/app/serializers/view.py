# Third party imports
from rest_framework import serializers

from plane.db.models import GlobalView, IssueView, IssueViewFavorite
from plane.utils.issue_filters import compile_filters, normalize_filters

# Module imports
from .base import BaseSerializer, DynamicBaseSerializer
from .project import ProjectLiteSerializer
from .workspace import WorkspaceLiteSerializer


class FilterPresetMixin:
    preset_field = "filters"

    def _query(self, filters, display):
        if not isinstance(display, dict):
            raise serializers.ValidationError(
                {"display_filters": "Expected an object."}
            )
        flags = normalize_filters(
            {k: display[k] for k in ("type", "sub_issue") if k in display}
        )
        return compile_filters({**filters, **flags})

    def validate(self, attrs):
        attrs = super().validate(attrs)
        key = self.preset_field
        if key not in attrs and "query_data" in self.initial_data:
            attrs[key] = self.initial_data["query_data"]
        if self.instance is None or key in attrs or "display_filters" in attrs:
            attrs[key] = normalize_filters(
                attrs.get(key, getattr(self.instance, key, {}))
            )
            display = attrs.get(
                "display_filters", getattr(self.instance, "display_filters", {})
            )
            attrs["query"] = self._query(attrs[key], display)
        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # Old views can have an empty query. Relative dates must also move on replay.
        if "query" in data:
            try:
                data["query"] = self._query(
                    normalize_filters(getattr(instance, self.preset_field)),
                    getattr(instance, "display_filters", {}),
                )
            except serializers.ValidationError:
                # Keep legacy invalid presets accessible for editing.
                pass
        return data


class GlobalViewSerializer(FilterPresetMixin, BaseSerializer):
    preset_field = "query_data"
    workspace_detail = WorkspaceLiteSerializer(source="workspace", read_only=True)

    class Meta:
        model = GlobalView
        fields = "__all__"
        read_only_fields = [
            "workspace",
            "query",
        ]


class IssueViewSerializer(FilterPresetMixin, DynamicBaseSerializer):
    is_favorite = serializers.BooleanField(read_only=True)
    project_detail = ProjectLiteSerializer(source="project", read_only=True)
    workspace_detail = WorkspaceLiteSerializer(source="workspace", read_only=True)

    class Meta:
        model = IssueView
        fields = "__all__"
        read_only_fields = [
            "workspace",
            "project",
            "query",
        ]


class IssueViewFavoriteSerializer(BaseSerializer):
    view_detail = IssueViewSerializer(source="issue_view", read_only=True)

    class Meta:
        model = IssueViewFavorite
        fields = "__all__"
        read_only_fields = [
            "workspace",
            "project",
            "user",
        ]

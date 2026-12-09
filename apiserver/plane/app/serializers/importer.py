from rest_framework import serializers

# Module imports
from .base import BaseSerializer
from .user import UserLiteSerializer
from .project import ProjectLiteSerializer
from .workspace import WorkspaceLiteSerializer
from plane.db.models import Importer
from plane.utils.importers.jira import (
    JiraDestinationError,
    validated_jira_metadata,
)


class ImporterSerializer(BaseSerializer):
    initiated_by_detail = UserLiteSerializer(
        source="initiated_by", read_only=True
    )
    project_detail = ProjectLiteSerializer(source="project", read_only=True)
    workspace_detail = WorkspaceLiteSerializer(
        source="workspace", read_only=True
    )

    def validate(self, attrs):
        attrs = super().validate(attrs)
        service = attrs.get("service", getattr(self.instance, "service", None))
        if service == "jira" and ("metadata" in attrs or "service" in attrs):
            try:
                attrs["metadata"] = validated_jira_metadata(
                    attrs.get(
                        "metadata", getattr(self.instance, "metadata", None)
                    )
                )
            except JiraDestinationError as exc:
                raise serializers.ValidationError(
                    {"metadata": str(exc)}
                ) from exc
        return attrs

    class Meta:
        model = Importer
        fields = "__all__"

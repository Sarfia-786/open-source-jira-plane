from rest_framework import serializers

# Module imports
from .base import BaseSerializer
from plane.db.models import ExporterHistory
from .user import UserLiteSerializer


class ExporterHistorySerializer(BaseSerializer):
    initiated_by_detail = UserLiteSerializer(
        source="initiated_by", read_only=True
    )

    class Meta:
        model = ExporterHistory
        fields = [
            "id",
            "created_at",
            "updated_at",
            "project",
            "provider",
            "status",
            "url",
            "initiated_by",
            "initiated_by_detail",
            "token",
            "created_by",
            "updated_by",
        ]
        read_only_fields = fields


class IssueExportRequestSerializer(serializers.Serializer):
    provider = serializers.ChoiceField(choices=("csv", "json", "xlsx"))
    project = serializers.ListField(child=serializers.UUIDField(), default=list)
    multiple = serializers.BooleanField(default=False)

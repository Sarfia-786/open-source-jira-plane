# Module imports
from rest_framework import serializers

from .base import BaseSerializer


from plane.db.models import State


class StateSerializer(BaseSerializer):
    def validate_name(self, value):
        if value == "Triage":
            raise serializers.ValidationError("Triage is reserved for Intake.")
        return value

    class Meta:
        model = State
        fields = [
            "id",
            "project_id",
            "workspace_id",
            "name",
            "color",
            "group",
            "default",
            "description",
            "sequence",
        ]
        read_only_fields = [
            "workspace",
            "project",
        ]


class StateLiteSerializer(BaseSerializer):
    class Meta:
        model = State
        fields = [
            "id",
            "name",
            "color",
            "group",
        ]
        read_only_fields = fields

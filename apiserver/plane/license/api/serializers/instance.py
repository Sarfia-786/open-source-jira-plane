from plane.app.serializers import BaseSerializer, UserAdminLiteSerializer
from plane.license.models import Instance, InstanceAdmin


class InstanceSerializer(BaseSerializer):
    """Public bootstrap information. Never expose license keys or admin details."""

    class Meta:
        model = Instance
        fields = (
            "instance_name",
            "version",
            "is_setup_done",
            "is_signup_screen_visited",
            "is_telemetry_enabled",
        )
        read_only_fields = ("version", "is_setup_done", "is_signup_screen_visited")


class InstanceAdminSerializer(BaseSerializer):
    user_detail = UserAdminLiteSerializer(source="user", read_only=True)

    class Meta:
        model = InstanceAdmin
        fields = ("id", "instance", "user", "role", "user_detail")
        read_only_fields = fields

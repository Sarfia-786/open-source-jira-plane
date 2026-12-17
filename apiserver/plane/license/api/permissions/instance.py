from rest_framework.permissions import BasePermission

from plane.license.models import Instance, InstanceAdmin
from plane.utils.instance_config_variables import resolve


def is_instance_admin(user):
    return (
        user.is_authenticated
        and user.is_active
        and not user.is_bot
        and InstanceAdmin.objects.filter(
            user=user, role=20, instance=Instance.objects.first()
        ).exists()
    )


def can_create_workspace(user):
    if not user.is_authenticated or not user.is_active:
        return False
    values = resolve({"WORKSPACE_CREATION": "all", "WORKSPACE_CREATION_ALLOWLIST": ""})
    policy = values["WORKSPACE_CREATION"]
    if policy == "all" or is_instance_admin(user):
        return True
    allowed = (
        (values["WORKSPACE_CREATION_ALLOWLIST"] or "").lower().replace(",", " ").split()
    )
    return (
        policy == "allowlist"
        and user.is_email_verified
        and (user.email or "").lower() in allowed
    )


class InstanceAdminPermission(BasePermission):
    def has_permission(self, request, view):
        return is_instance_admin(request.user)

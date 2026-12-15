from rest_framework.permissions import BasePermission, SAFE_METHODS

from plane.db.models import ProjectMember
from plane.db.models.workspace import WorkspaceRole
from .workspace import has_workspace_role


WRITERS = (WorkspaceRole.ADMIN, WorkspaceRole.MEMBER)


class ProjectLitePermission(BasePermission):
    """Personal project actions require active membership at both levels."""

    workspace_write_roles = WorkspaceRole.values
    project_write_roles = WorkspaceRole.values

    def has_permission(self, request, view):
        read = request.method in SAFE_METHODS
        if not view.project_id or not has_workspace_role(
            request,
            view,
            roles=WorkspaceRole.values if read else self.workspace_write_roles,
        ):
            return False
        return ProjectMember.objects.filter(
            member=request.user,
            workspace__slug=view.workspace_slug,
            project_id=view.project_id,
            project__workspace__slug=view.workspace_slug,
            is_active=True,
            role__in=(
                WorkspaceRole.values if read else self.project_write_roles
            ),
        ).exists()


class ProjectEntityPermission(ProjectLitePermission):
    workspace_write_roles = WRITERS
    project_write_roles = WRITERS


class ProjectMemberPermission(ProjectEntityPermission):
    """Require membership of the specified project even for POST requests."""


class ProjectAdminPermission(ProjectEntityPermission):
    project_write_roles = (WorkspaceRole.ADMIN,)


class ProjectBasePermission(ProjectAdminPermission):
    def has_permission(self, request, view):
        # Project discovery is filtered by the view's public/private queryset.
        if request.method in SAFE_METHODS and "project_id" not in view.kwargs:
            return has_workspace_role(request, view)
        if not view.project_id:
            roles = (
                WRITERS if request.method == "POST" else (WorkspaceRole.ADMIN,)
            )
            return has_workspace_role(request, view, roles=roles)
        return super().has_permission(request, view)

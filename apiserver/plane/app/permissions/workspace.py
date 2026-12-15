from rest_framework.permissions import BasePermission, SAFE_METHODS

from plane.db.models.workspace import WorkspaceMember, WorkspaceRole


def has_workspace_role(
    request, view, *, roles=WorkspaceRole.values, owner=False
):
    if not request.user.is_authenticated or not view.workspace_slug:
        return False
    membership = WorkspaceMember.objects.filter(
        workspace__slug=view.workspace_slug,
        member=request.user,
        role__in=roles,
        is_active=True,
    )
    if owner:
        membership = membership.filter(workspace__owner=request.user)
    return membership.exists()


class WorkspaceViewerPermission(BasePermission):
    def has_permission(self, request, view):
        return has_workspace_role(request, view)


class WorkspaceUserPermission(WorkspaceViewerPermission):
    """Every active member can update their preferences or leave."""


class WorkSpaceAdminPermission(BasePermission):
    def has_permission(self, request, view):
        return has_workspace_role(request, view, roles=[WorkspaceRole.ADMIN])


class WorkspaceOwnerPermission(BasePermission):
    def has_permission(self, request, view):
        return has_workspace_role(
            request, view, roles=[WorkspaceRole.ADMIN], owner=True
        )


class WorkspaceEntityPermission(WorkSpaceAdminPermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return has_workspace_role(request, view)
        return super().has_permission(request, view)


class WorkSpaceBasePermission(WorkspaceEntityPermission):
    def has_permission(self, request, view):
        if not view.workspace_slug:
            # Listing one's workspaces and creating a new one have no slug.
            return request.user.is_authenticated and (
                request.method in SAFE_METHODS or request.method == "POST"
            )
        if request.method == "DELETE":
            return WorkspaceOwnerPermission().has_permission(request, view)
        return super().has_permission(request, view)

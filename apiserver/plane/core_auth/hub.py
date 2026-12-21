"""Read-only access check for the workspace roadmap."""

from django.views.decorators.http import require_GET

from plane.core_auth.guard import AuthError, enforce_auth_guard, no_store_json_response
from plane.r40_isolated.registry import catalog


@require_GET
def workspace_hub(request, slug):
    try:
        principal = enforce_auth_guard(request, resource_workspace_slug=slug)
    except AuthError as exc:
        return exc.to_response()

    return no_store_json_response(
        {
            "workspace": principal.workspace_slug,
            "role": principal.primary_role,
            "features": catalog(principal),
        }
    )

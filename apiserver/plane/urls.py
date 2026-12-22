"""Plane URL configuration."""

from django.conf import settings
from django.urls import include, path
from django.views.generic import TemplateView

from plane.core_auth.hub import workspace_hub
from plane.r40_isolated.registry import urlpatterns as feature_urls

urlpatterns = [
    *feature_urls(),
    path(
        "api/workspaces/<slug:slug>/r40-hub/", workspace_hub, name="workspace-r40-hub"
    ),
    path("", TemplateView.as_view(template_name="index.html")),
    path("api/", include("plane.app.urls")),
    path("api/public/", include("plane.space.urls")),
    path("api/instances/", include("plane.license.urls")),
    path("api/v1/", include("plane.api.urls")),
    path("", include("plane.web.urls")),
]


if settings.DEBUG and "debug_toolbar" in settings.INSTALLED_APPS:
    from debug_toolbar.toolbar import debug_toolbar_urls

    urlpatterns += debug_toolbar_urls()

from django.urls import path

from plane.app.views import (
    GPTIntegrationEndpoint,
    ReleaseNotesEndpoint,
    UnsplashEndpoint,
)
from plane.app.views.external import (
    AIProviderSettingEndpoint,
    WorkspaceAIProviderSettingEndpoint,
)

urlpatterns = [
    path(
        "unsplash/",
        UnsplashEndpoint.as_view(),
        name="unsplash",
    ),
    path(
        "release-notes/",
        ReleaseNotesEndpoint.as_view(),
        name="release-notes",
    ),
    path(
        "users/me/ai-provider/",
        AIProviderSettingEndpoint.as_view(),
        name="personal-ai-provider",
    ),
    path(
        "workspaces/<str:slug>/ai-provider/",
        WorkspaceAIProviderSettingEndpoint.as_view(),
        name="workspace-ai-provider",
    ),
    path(
        "workspaces/<str:slug>/projects/<uuid:project_id>/ai-assistant/",
        GPTIntegrationEndpoint.as_view(),
        name="importer",
    ),
]

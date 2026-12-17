from django.urls import path


from plane.app.views import (
    AssetDownloadEndpoint,
    FileAssetEndpoint,
    UserAssetsEndpoint,
    FileAssetViewSet,
)


urlpatterns = [
    path(
        "assets/<path:key>",
        AssetDownloadEndpoint.as_view(),
        name="asset-download",
    ),
    path(
        "workspaces/<str:slug>/file-assets/",
        FileAssetEndpoint.as_view(http_method_names=["post", "options"]),
        name="file-assets",
    ),
    path(
        "workspaces/file-assets/<uuid:workspace_id>/<str:asset_key>/",
        FileAssetEndpoint.as_view(
            http_method_names=["get", "head", "delete", "options"]
        ),
        name="file-assets",
    ),
    path(
        "users/file-assets/",
        UserAssetsEndpoint.as_view(http_method_names=["post", "options"]),
        name="user-file-assets",
    ),
    path(
        "users/file-assets/<str:asset_key>/",
        UserAssetsEndpoint.as_view(
            http_method_names=["get", "head", "delete", "options"]
        ),
        name="user-file-assets",
    ),
    path(
        "workspaces/file-assets/<uuid:workspace_id>/<str:asset_key>/restore/",
        FileAssetViewSet.as_view(
            {
                "post": "restore",
            }
        ),
        name="file-assets-restore",
    ),
]

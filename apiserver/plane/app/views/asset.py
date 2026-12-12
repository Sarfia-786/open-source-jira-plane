from django.db.models import F
from django.http import Http404, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.utils.cache import add_never_cache_headers

from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework_simplejwt.authentication import JWTAuthentication

from .base import BaseAPIView, BaseViewSet
from plane.app.permissions.workspace import Admin, Owner
from plane.app.serializers import FileAssetSerializer
from plane.db.models import FileAsset, IssueAttachment, WorkspaceMember
from plane.utils.storage import signed_download_url


class AssetAuthentication(JWTAuthentication):
    def get_header(self, request):
        # Browser image and download requests cannot set a Bearer header.
        # Accept the web client's existing JWT cookie on this read-only view.
        header = super().get_header(request)
        token = request.COOKIES.get("accessToken")
        if header is None and token and request.method in ("GET", "HEAD"):
            return f"Bearer {token}".encode()
        return header


def can_download(user, key):
    # The built-in cover picker uses a dedicated, non-user-writable prefix.
    if key.startswith("static/project-cover/"):
        return (
            not any(part in ("", ".", "..") for part in key.split("/"))
            and "\\" not in key
        )

    memberships = WorkspaceMember.objects.filter(member=user, is_active=True)
    asset = (
        FileAsset.objects.filter(asset=key, is_deleted=False)
        .select_related("created_by")
        .only(
            "asset",
            "workspace_id",
            "created_by__avatar",
            "created_by__cover_image",
        )
        .first()
    )
    if asset:
        if asset.workspace_id:
            return memberships.filter(workspace_id=asset.workspace_id).exists()
        if asset.created_by_id == user.id:
            return True
        # Only the owner's current profile images are visible to teammates.
        owner = asset.created_by
        if not owner or asset.asset.url not in (
            owner.avatar,
            owner.cover_image,
        ):
            return False
        return WorkspaceMember.objects.filter(
            member=owner,
            is_active=True,
            workspace_id__in=memberships.values("workspace_id"),
        ).exists()

    # A workspace member must also have access to the attachment's project.
    return IssueAttachment.objects.filter(
        asset=key,
        workspace_id__in=memberships.values("workspace_id"),
        issue__project_id=F("project_id"),
        project__workspace_id=F("workspace_id"),
        project__project_projectmember__member=user,
        project__project_projectmember__is_active=True,
    ).exists()


class AssetDownloadEndpoint(BaseAPIView):
    authentication_classes = [AssetAuthentication]

    def get(self, request, key):
        if not can_download(request.user, key):
            raise Http404
        response = HttpResponseRedirect(
            signed_download_url(key, request.method)
        )
        add_never_cache_headers(response)
        response["Referrer-Policy"] = "no-referrer"
        return response


def workspace_asset(
    user, workspace_id, asset_key, *, deleted=False, edit=False
):
    membership = get_object_or_404(
        WorkspaceMember, member=user, workspace_id=workspace_id, is_active=True
    )
    assets = FileAsset.objects.filter(
        workspace_id=workspace_id,
        asset=f"{workspace_id}/{asset_key}",
        is_deleted=deleted,
    )
    if edit and membership.role not in (Admin, Owner):
        assets = assets.filter(created_by=user)
    return get_object_or_404(assets)


class FileAssetEndpoint(BaseAPIView):
    parser_classes = (MultiPartParser, FormParser, JSONParser)

    def get(self, request, workspace_id, asset_key):
        asset = workspace_asset(request.user, workspace_id, asset_key)
        return Response(
            {"data": [FileAssetSerializer(asset).data], "status": True}
        )

    def post(self, request, slug):
        membership = get_object_or_404(
            WorkspaceMember,
            workspace__slug=slug,
            member=request.user,
            is_active=True,
        )
        serializer = FileAssetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(workspace_id=membership.workspace_id)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def delete(self, request, workspace_id, asset_key):
        asset = workspace_asset(
            request.user, workspace_id, asset_key, edit=True
        )
        asset.is_deleted = True
        asset.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class FileAssetViewSet(BaseViewSet):
    def restore(self, request, workspace_id, asset_key):
        asset = workspace_asset(
            request.user, workspace_id, asset_key, deleted=True, edit=True
        )
        asset.is_deleted = False
        asset.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserAssetsEndpoint(BaseAPIView):
    parser_classes = (MultiPartParser, FormParser)

    def get_asset(self, request, asset_key):
        return get_object_or_404(
            FileAsset,
            asset=asset_key,
            created_by=request.user,
            workspace=None,
            is_deleted=False,
        )

    def get(self, request, asset_key):
        asset = self.get_asset(request, asset_key)
        return Response(
            {"data": FileAssetSerializer(asset).data, "status": True}
        )

    def post(self, request):
        serializer = FileAssetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def delete(self, request, asset_key):
        asset = self.get_asset(request, asset_key)
        asset.is_deleted = True
        asset.save()
        return Response(status=status.HTTP_204_NO_CONTENT)

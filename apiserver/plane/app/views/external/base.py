import os
from html import escape

import requests
from cryptography.fernet import InvalidToken
from rest_framework import serializers, status
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from plane.app.permissions import WorkspaceViewerPermission
from plane.app.serializers import ProjectLiteSerializer, WorkspaceLiteSerializer
from plane.app.views.base import BaseAPIView
from plane.db.models import (
    AIProviderSetting,
    Project,
    ProjectMember,
    Workspace,
    WorkspaceMember,
)
from plane.license.utils.encryption import encrypt_data
from plane.license.utils.instance_value import get_configuration_value
from plane.utils.integrations.github import get_release_notes

from .providers import PROVIDERS, ProviderError, resolve_provider


class ProviderInput(serializers.Serializer):
    provider = serializers.ChoiceField(choices=AIProviderSetting.Provider.choices)
    model = serializers.RegexField(
        r"^[A-Za-z0-9][A-Za-z0-9._:-]*\Z", max_length=128, allow_blank=True, default=""
    )
    api_key = serializers.RegexField(r"^[!-~]+\Z", write_only=True, max_length=2048)


class AIProviderSettingEndpoint(BaseAPIView):
    """The authenticated user is the only possible personal settings owner."""

    def owner(self, request):
        return {"user": request.user}

    def get(self, request, **kwargs):
        saved = (
            AIProviderSetting.objects.filter(**self.owner(request))
            .values("provider", "model")
            .first()
        )
        return Response(
            {
                "configuration": saved,
                "defaults": {
                    name: cls.default_model for name, cls in PROVIDERS.items()
                },
            }
        )

    def put(self, request, **kwargs):
        serializer = ProviderInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        provider = data["provider"]
        AIProviderSetting.objects.update_or_create(
            **self.owner(request),
            defaults={
                "provider": provider,
                "model": data["model"] or PROVIDERS[provider].default_model,
                "encrypted_key": encrypt_data(data["api_key"]),
            },
        )
        return self.get(request)

    def delete(self, request, **kwargs):
        AIProviderSetting.objects.filter(**self.owner(request)).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CanManageWorkspaceAI(BasePermission):
    def has_permission(self, request, view):
        # The settings UI uses ADMIN=20. Role 15 is a regular member there.
        return (
            request.user.is_authenticated
            and WorkspaceMember.objects.filter(
                member=request.user,
                workspace__slug=view.workspace_slug,
                is_active=True,
                role=20,
            ).exists()
        )


class WorkspaceAIProviderSettingEndpoint(AIProviderSettingEndpoint):
    permission_classes = [CanManageWorkspaceAI]

    def owner(self, request):
        return {"workspace": Workspace.objects.get(slug=self.workspace_slug)}


class CanUseAssistant(BasePermission):
    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and ProjectMember.objects.filter(
                workspace__slug=view.workspace_slug,
                project_id=view.project_id,
                member=request.user,
                role__in=[15, 20],
                is_active=True,
            ).exists()
        )


class AssistantThrottle(UserRateThrottle):
    scope = "ai_assistant"
    rate = "20/min"


class AssistantInput(serializers.Serializer):
    task = serializers.CharField(max_length=2048)
    prompt = serializers.CharField(allow_blank=True, default="", max_length=50000)
    # Older clients only send task and prompt.
    expected = serializers.DictField(child=serializers.CharField(), required=False)


class GPTIntegrationEndpoint(BaseAPIView):
    permission_classes = [WorkspaceViewerPermission, CanUseAssistant]

    def get_throttles(self):
        return [AssistantThrottle()] if self.request.method == "POST" else []

    def get(self, request, slug, project_id):
        workspace = Workspace.objects.get(slug=slug)
        try:
            provider = resolve_provider(request.user, workspace)
        except InvalidToken:
            return Response({"error": "Re-enter the configured AI key."}, status=503)
        return Response({"configuration": provider.metadata() if provider else None})

    def post(self, request, slug, project_id):
        serializer = AssistantInput(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "error": "Provide a task (up to 2,048 characters) and at most 50,000 characters of content."
                },
                status=400,
            )
        data = serializer.validated_data
        project = Project.objects.select_related("workspace").get(
            pk=project_id, workspace__slug=slug
        )
        try:
            provider = resolve_provider(request.user, project.workspace)
            if not provider:
                return Response(
                    {"error": "Configure a personal or workspace AI provider first."},
                    status=400,
                )
            if "expected" in data and data["expected"] != provider.metadata():
                return Response(
                    {
                        "error": "AI settings changed. Reopen the assistant to review the provider."
                    },
                    status=409,
                )
            text = provider.generate(f"{data['task']}\n{data['prompt']}")
        except InvalidToken:
            return Response({"error": "Re-enter the configured AI key."}, status=503)
        except ProviderError as error:
            return Response({"error": str(error)}, status=error.status)

        return Response(
            {
                "response": text,
                "response_html": escape(text).replace("\n", "<br/>"),
                "project_detail": ProjectLiteSerializer(project).data,
                "workspace_detail": WorkspaceLiteSerializer(project.workspace).data,
            }
        )


class ReleaseNotesEndpoint(BaseAPIView):
    def get(self, request):
        release_notes = get_release_notes()
        return Response(release_notes, status=status.HTTP_200_OK)


class UnsplashEndpoint(BaseAPIView):
    def get(self, request):
        (UNSPLASH_ACCESS_KEY,) = get_configuration_value(
            [
                {
                    "key": "UNSPLASH_ACCESS_KEY",
                    "default": os.environ.get("UNSPLASH_ACCESS_KEY"),
                }
            ]
        )
        # Check unsplash access key
        if not UNSPLASH_ACCESS_KEY:
            return Response([], status=status.HTTP_200_OK)

        # Query parameters
        query = request.GET.get("query", False)
        page = request.GET.get("page", 1)
        per_page = request.GET.get("per_page", 20)

        url = (
            f"https://api.unsplash.com/search/photos/?client_id={UNSPLASH_ACCESS_KEY}&query={query}&page=${page}&per_page={per_page}"
            if query
            else f"https://api.unsplash.com/photos/?client_id={UNSPLASH_ACCESS_KEY}&page={page}&per_page={per_page}"
        )

        headers = {
            "Content-Type": "application/json",
        }

        resp = requests.get(url=url, headers=headers)
        return Response(resp.json(), status=resp.status_code)

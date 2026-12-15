import json
from functools import partial

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.html import escape
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.response import Response

from plane.app.serializers import IssueCreateSerializer
from plane.bgtasks.issue_activites_task import issue_activity
from plane.bgtasks.webhook_task import send_webhook
from plane.db.models import HomeDraft

from .home import HomeItemViewSet


class DraftSerializer(serializers.ModelSerializer):
    project_id = serializers.UUIDField(required=False, allow_null=True)

    class Meta:
        model = HomeDraft
        fields = ("id", "name", "description", "project_id", "updated_at")

    def validate_project_id(self, value):
        if (
            value
            and not self.context["view"].writable_projects.filter(pk=value).exists()
        ):
            raise serializers.ValidationError("Choose a project you can write to.")
        return value


class DraftViewSet(HomeItemViewSet):
    model = HomeDraft
    serializer_class = DraftSerializer

    @transaction.atomic
    def partial_update(self, request, *args, **kwargs):
        # A concurrent edit must never resurrect a published draft.
        draft = get_object_or_404(
            self.get_queryset().select_for_update(), pk=kwargs["pk"]
        )
        serializer = self.get_serializer(draft, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def publish(self, request, slug, pk):
        draft = get_object_or_404(self.get_queryset().select_for_update(), pk=pk)
        if not draft.project_id:
            raise serializers.ValidationError(
                {"project_id": "Choose a project before publishing."}
            )
        project = get_object_or_404(self.writable_projects, pk=draft.project_id)
        payload = {
            "name": draft.name,
            "description_html": "<p>"
            + str(escape(draft.description)).replace("\n", "<br>")
            + "</p>",
        }
        serializer = IssueCreateSerializer(
            data=payload,
            context={
                "project_id": project.id,
                "workspace_id": project.workspace_id,
                "default_assignee_id": project.default_assignee_id,
            },
        )
        serializer.is_valid(raise_exception=True)
        issue = serializer.save()
        draft.delete()
        result = {"id": str(issue.id), "project_id": str(project.id)}
        origin = request.META.get("HTTP_ORIGIN")
        transaction.on_commit(
            partial(
                issue_activity.delay,
                type="issue.activity.created",
                requested_data=json.dumps(payload),
                actor_id=str(request.user.id),
                issue_id=result["id"],
                project_id=result["project_id"],
                current_instance=None,
                epoch=int(timezone.now().timestamp()),
                notification=True,
                origin=origin,
            ),
            robust=True,
        )
        transaction.on_commit(
            partial(
                send_webhook.delay,
                event="issue",
                payload=result,
                kw={"project_id": result["project_id"]},
                action="POST",
                slug=slug,
                bulk=False,
                current_site=origin,
            ),
            robust=True,
        )
        return Response(result, status=status.HTTP_201_CREATED)

from collections import defaultdict

from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from plane.db.models import (
    Cycle,
    Issue,
    IssueView,
    Module,
    Page,
    RecentVisit,
    WorkspaceMember,
)

from .home import HomeItemViewSet

HISTORY_LIMIT = 20


class VisitSerializer(serializers.ModelSerializer):
    kind = serializers.ChoiceField(
        choices=("project", "issue", "page", "module", "cycle", "view")
    )

    class Meta:
        model = RecentVisit
        fields = ("id", "kind", "entity_id", "updated_at")


class RecentVisitViewSet(HomeItemViewSet):
    model = RecentVisit
    serializer_class = VisitSerializer
    http_method_names = ["get", "post", "delete", "head", "options"]

    def targets(self, kind, ids):
        if kind == "project":
            return {
                p.id: {"project_id": p.id, "name": p.name}
                for p in self.projects.filter(id__in=ids)
            }

        # Re-resolve names and permissions in batches, including after a page
        # changes visibility, a project is disabled or a user loses access.
        sources = {
            "issue": Issue.issue_objects.all(),
            "module": Module.objects.filter(project__module_view=True),
            "cycle": Cycle.objects.filter(project__cycle_view=True),
            "page": Page.objects.filter(
                Q(access=0) | Q(owned_by=self.request.user),
                archived_at=None,
                project__page_view=True,
            ),
            "view": IssueView.objects.filter(
                Q(access=1) | Q(created_by=self.request.user),
                project__issue_views_view=True,
            ),
        }
        items = (
            sources[kind]
            .filter(
                workspace_id=self.membership.workspace_id,
                project__in=self.projects,
                id__in=ids,
            )
            .select_related("project")
        )
        return {
            item.id: {
                "project_id": item.project_id,
                "name": item.name,
                "identifier": item.project.identifier,
                "sequence_id": getattr(item, "sequence_id", None),
            }
            for item in items
        }

    def list(self, request, slug):
        visits = list(self.get_queryset()[:HISTORY_LIMIT])
        ids = defaultdict(list)
        for visit in visits:
            ids[visit.kind].append(visit.entity_id)
        targets = {kind: self.targets(kind, keys) for kind, keys in ids.items()}
        return Response(
            [
                {
                    **self.get_serializer(visit).data,
                    **targets[visit.kind][visit.entity_id],
                }
                for visit in visits
                if visit.entity_id in targets[visit.kind]
            ]
        )

    def retrieve(self, request, slug, pk):
        visit = self.get_object()
        target = self.targets(visit.kind, [visit.entity_id]).get(visit.entity_id)
        if target is None:
            raise NotFound()
        return Response({**self.get_serializer(visit).data, **target})

    @transaction.atomic
    def create(self, request, slug):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        kind = serializer.validated_data["kind"]
        entity_id = serializer.validated_data["entity_id"]
        target = self.targets(kind, [entity_id]).get(entity_id)
        if target is None:
            raise NotFound()
        # Serialize writes per membership to keep the bound across browser tabs.
        get_object_or_404(
            WorkspaceMember.objects.select_for_update(),
            pk=self.membership.pk,
            is_active=True,
        )
        visit, created = RecentVisit.objects.update_or_create(
            membership=self.membership, kind=kind, entity_id=entity_id
        )
        stale = self.get_queryset().values("pk")[HISTORY_LIMIT:]
        self.get_queryset().filter(pk__in=stale).delete()
        return Response(
            {**self.get_serializer(visit).data, **target},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @action(detail=False, methods=["delete"])
    def clear(self, request, slug):
        self.get_queryset().delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

from rest_framework import serializers

from plane.db.models import Sticky

from .home import HomeItemViewSet


class StickySerializer(serializers.ModelSerializer):
    class Meta:
        model = Sticky
        fields = ("id", "body", "color", "updated_at")


class StickyViewSet(HomeItemViewSet):
    model = Sticky
    serializer_class = StickySerializer

from urllib.parse import urlsplit

from rest_framework import serializers

from plane.db.models import QuickLink

from .home import HomeItemViewSet


class QuickLinkSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuickLink
        fields = ("id", "title", "url", "pinned", "updated_at")

    def validate_url(self, value):
        parts = urlsplit(value)
        if (
            parts.scheme not in ("https", "http")
            or parts.username is not None
            or "\\" in value
        ):
            raise serializers.ValidationError(
                "Use an HTTP or HTTPS link without credentials."
            )
        return value


class QuickLinkViewSet(HomeItemViewSet):
    model = QuickLink
    serializer_class = QuickLinkSerializer

import json

from django.core.serializers.json import DjangoJSONEncoder

from plane.db.models import AnalyticView
from plane.utils.analytics import chart_filters, chart_params

from .base import BaseSerializer


class AnalyticViewSerializer(BaseSerializer):
    class Meta:
        model = AnalyticView
        fields = "__all__"
        read_only_fields = ["workspace", "query"]

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if self.instance is None or "query_dict" in attrs:
            params = chart_params(attrs.get("query_dict", {}))
            attrs["query_dict"] = params
            # Keep the legacy JSON field. Replay uses current permissions and
            # validated query_dict rather than trusting stored ORM lookups.
            attrs["query"] = json.loads(
                json.dumps(chart_filters(params), cls=DjangoJSONEncoder)
            )
        return attrs

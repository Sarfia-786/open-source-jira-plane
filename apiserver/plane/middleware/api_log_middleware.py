"""Retain operational API-key metadata without logging credentials or payloads."""

import logging

from django.db import DatabaseError, transaction
from django.utils.crypto import salted_hmac

from plane.db.models import APIActivityLog

logger = logging.getLogger(__name__)


class APITokenLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        key = request.headers.get("X-Api-Key")
        match = request.resolver_match
        if (
            not key
            or match is None
            or request.path_info.rstrip("/").endswith(
                ("/ai-provider", "/ai-assistant", "/r40-hub")
            )
        ):
            return response

        # Route templates contain no path parameters supplied by the user.
        # Omit request/response bodies, query strings, user agents and headers.
        fingerprint = salted_hmac("plane.api.activity", key, algorithm="sha256")
        try:
            with transaction.atomic():
                APIActivityLog.objects.create(
                    token_identifier=fingerprint.hexdigest(),
                    path=match.route[:255],
                    method=request.method[:10],
                    response_code=response.status_code,
                    ip_address=request.META.get("REMOTE_ADDR"),
                )
        except DatabaseError:
            # Keep the already completed request's semantics. Database error
            # messages can contain row values, so emit only a fixed diagnostic.
            logger.error("Unable to persist API activity metadata")
        return response

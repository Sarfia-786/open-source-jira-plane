"""Workspace-scoped receipts for committed feature mutations."""

from typing import ClassVar

from django.db import models


class IdempotencyKey(models.Model):
    id = models.BigAutoField(primary_key=True)
    tenant = models.ForeignKey("db.Workspace", on_delete=models.CASCADE)
    idempotency_key = models.CharField(max_length=64)
    request_hash = models.CharField(max_length=64)
    response = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "idempotency_keys"
        constraints: ClassVar = [
            models.UniqueConstraint(
                fields=["tenant", "idempotency_key"], name="unique_r40_tenant_request"
            )
        ]

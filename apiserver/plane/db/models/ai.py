from django.conf import settings
from django.db import models

from .base import BaseModel


class AIProviderSetting(BaseModel):
    """One active provider for a workspace or a person, never both."""

    class Provider(models.TextChoices):
        OPENAI = "openai", "OpenAI"
        ANTHROPIC = "anthropic", "Anthropic"
        GEMINI = "gemini", "Gemini"

    workspace = models.OneToOneField(
        "db.Workspace", on_delete=models.CASCADE, null=True, related_name="+"
    )
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, related_name="+"
    )
    provider = models.CharField(max_length=16, choices=Provider.choices)
    model = models.CharField(max_length=128)
    encrypted_key = models.TextField(editable=False)

    class Meta:
        db_table = "ai_provider_settings"
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(workspace__isnull=False, user__isnull=True)
                    | models.Q(workspace__isnull=True, user__isnull=False)
                ),
                name="ai_provider_exactly_one_owner",
            )
        ]

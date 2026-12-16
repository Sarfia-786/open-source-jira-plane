import uuid

from django.db import models

from plane.db.mixins import TimeAuditModel


class HomePreference(models.Model):
    membership = models.OneToOneField(
        "db.WorkspaceMember", primary_key=True, on_delete=models.CASCADE
    )
    widgets = models.JSONField()

    class Meta:
        db_table = "home_preferences"


class PersonalItem(TimeAuditModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    membership = models.ForeignKey("db.WorkspaceMember", on_delete=models.CASCADE)

    class Meta:
        abstract = True
        ordering = ("-updated_at", "id")


class QuickLink(PersonalItem):
    title = models.CharField(max_length=120)
    url = models.URLField(max_length=2048)
    pinned = models.BooleanField(default=True)

    class Meta(PersonalItem.Meta):
        db_table = "home_quick_links"
        ordering = ("-pinned", "-updated_at", "id")


class Sticky(PersonalItem):
    body = models.TextField(max_length=4000)
    color = models.CharField(
        max_length=12,
        choices=[(name, name.title()) for name in ("amber", "green", "blue", "rose")],
        default="amber",
    )

    class Meta(PersonalItem.Meta):
        db_table = "home_stickies"


class RecentVisit(PersonalItem):
    # Never persist the title or the URL. Re-check access when rendering history.
    kind = models.CharField(max_length=12)
    entity_id = models.UUIDField()

    class Meta(PersonalItem.Meta):
        db_table = "home_recent_visits"
        constraints = [
            models.UniqueConstraint(
                fields=["membership", "kind", "entity_id"], name="unique_home_visit"
            )
        ]


class HomeDraft(PersonalItem):
    """Personal text stays out of project issue feeds until explicitly published."""

    name = models.CharField(max_length=255)
    description = models.TextField(max_length=20000, blank=True)
    project = models.ForeignKey("db.Project", null=True, on_delete=models.SET_NULL)

    class Meta(PersonalItem.Meta):
        db_table = "home_drafts"

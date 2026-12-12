"""Keep saved image links usable after the uploads bucket becomes private."""

import re
from urllib.parse import urlsplit

from django.conf import settings
from django.db import migrations, models
from django.db.models.functions import Cast


def migrate_urls(apps, schema_editor):
    # Only match Plane upload paths on the configured legacy storage origins.
    # External avatars, ordinary links and export URLs must remain unchanged.
    bucket = re.escape(settings.AWS_STORAGE_BUCKET_NAME)
    web = re.escape(urlsplit(settings.WEB_URL).netloc)
    s3 = r"s3([.-][a-z0-9-]+)?\.amazonaws\.com"
    origins = rf"({web}/{bucket}|{bucket}\.{s3}|{s3}/{bucket})"
    keys = r"((user-|[0-9a-f-]{36}/)[0-9a-f]{32}-|static/project-cover/)"
    prefix = rf"https?://{origins}/(?={keys})"
    new_url = settings.WEB_URL + "/api/assets/"
    fields = {
        "User": ("avatar", "cover_image"),
        "Workspace": ("logo",),
        "Project": ("cover_image", "description_html", "description_text"),
        "Module": ("description_html", "description_text"),
        "Issue": ("description_html", "description"),
        "IssueComment": ("comment_html", "comment_json", "attachments"),
        "Page": ("description_html", "description"),
        "PageBlock": ("description_html", "description"),
        "Dashboard": ("description_html",),
    }
    for name, columns in fields.items():
        model = apps.get_model("db", name)
        for column in columns:
            # Replace every embedded URL in HTML and structured editor data
            # in PostgreSQL, without loading all workspace documents in Python.
            value = Cast(column, models.TextField())
            replacement = models.Func(
                value,
                models.Value(prefix),
                models.Value(new_url),
                models.Value("g"),
                function="REGEXP_REPLACE",
                output_field=models.TextField(),
            )
            field = model._meta.get_field(column)
            if not isinstance(field, (models.CharField, models.TextField)):
                replacement = Cast(replacement, field)
            rows = model.objects.using(schema_editor.connection.alias)
            rows.alias(old_value=value).filter(old_value__regex=prefix).update(
                **{column: replacement}
            )


class Migration(migrations.Migration):
    dependencies = [("db", "0060_cycle_progress_snapshot")]

    operations = [
        migrations.RunPython(migrate_urls, migrations.RunPython.noop),
        migrations.AddIndex(
            model_name="fileasset",
            index=models.Index(fields=["asset"], name="file_asset_key_idx"),
        ),
        migrations.AddIndex(
            model_name="issueattachment",
            index=models.Index(fields=["asset"], name="attachment_key_idx"),
        ),
    ]

from tempfile import TemporaryFile

from celery import shared_task
from django.db import transaction
from django.db.models.functions import Now

from plane.db.models import ExporterHistory
from plane.utils.porters.archive import write_archive
from plane.utils.porters.storage import upload_archive


@shared_task(acks_late=True, reject_on_worker_lost=True)
def issue_export_task(
    provider, workspace_id, project_ids, token_id, multiple, slug
):
    # Keep the task signature for messages enqueued before the deployment.
    history = ExporterHistory.objects.filter(
        token=token_id, workspace_id=workspace_id
    )
    pending = history.exclude(status="completed")
    pending.exclude(status="processing").update(
        status="processing", reason="", updated_at=Now()
    )
    try:
        with transaction.atomic():
            # One writer per archive. A redelivery can reclaim the row after a worker exits.
            export = pending.select_for_update(skip_locked=True).first()
            if export is None:
                return
            key = f"{export.workspace_id}/export-{export.token}.zip"
            with TemporaryFile() as archive:
                write_archive(archive, export, multiple)
                url = upload_archive(archive, key)
            history.update(
                status="completed",
                url=url,
                key=key,
                reason="",
                updated_at=Now(),
            )
    except Exception as exc:
        pending.update(status="failed", reason=str(exc), updated_at=Now())
        raise

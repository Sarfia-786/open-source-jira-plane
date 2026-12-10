from tempfile import TemporaryFile

from celery import shared_task

from plane.db.models import ExporterHistory
from plane.utils.porters.archive import write_archive
from plane.utils.porters.storage import upload_archive


@shared_task(acks_late=True)
def issue_export_task(provider, workspace_id, project_ids, token_id, multiple, slug):
    # Keep the task signature for messages enqueued before the deployment.
    history = ExporterHistory.objects.filter(token=token_id, workspace_id=workspace_id)
    pending = history.exclude(status="completed")
    if not pending.update(status="processing", reason=""):
        return
    export = history.get()
    key = f"{export.workspace_id}/export-{export.token}.zip"
    try:
        with TemporaryFile() as archive:
            write_archive(archive, export, multiple)
            url = upload_archive(archive, key)
        history.update(status="completed", url=url, key=key, reason="")
    except Exception as exc:
        pending.update(status="failed", reason=str(exc))
        raise

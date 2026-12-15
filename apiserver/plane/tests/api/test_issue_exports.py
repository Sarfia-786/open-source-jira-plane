import csv
import io
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from urllib.parse import urlsplit
from urllib.request import urlopen
from zipfile import ZipFile

from celery.contrib.testing.worker import start_worker
from django.db import connections, transaction
from django.test import TransactionTestCase, override_settings
from django.urls import reverse
from kombu.exceptions import OperationalError
from openpyxl import load_workbook
from rest_framework.test import APIClient

from plane.bgtasks.export_task import issue_export_task
from plane.celery import app
from plane.db.models import (
    ExporterHistory,
    Issue,
    IssueAssignee,
    IssueLabel,
    Label,
    Project,
    ProjectMember,
    User,
    Workspace,
    WorkspaceMember,
)
from plane.utils.porters.archive import write_archive


@contextmanager
def object_store():
    # Exercise boto3 upload and URL generation over HTTP without cloud credentials.
    objects = {}

    class Handler(BaseHTTPRequestHandler):
        def do_PUT(self):
            objects[self.path] = self.rfile.read(
                int(self.headers["Content-Length"])
            )
            self.send_response(200)
            self.end_headers()

        def do_GET(self):
            content = objects[urlsplit(self.path).path]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(content)

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        host = f"127.0.0.1:{server.server_port}"
        try:
            with override_settings(
                USE_MINIO=True,
                AWS_S3_ENDPOINT_URL=f"http://{host}",
                AWS_S3_URL_PROTOCOL="http:",
                AWS_S3_CUSTOM_DOMAIN=f"{host}/uploads",
                AWS_STORAGE_BUCKET_NAME="uploads",
                AWS_REGION="us-east-1",
                AWS_ACCESS_KEY_ID="test",
                AWS_SECRET_ACCESS_KEY="test",
            ):
                yield
        finally:
            server.shutdown()
            thread.join()


def read_rows(data, provider):
    if provider == "json":
        return json.loads(data)
    if provider == "csv":
        return list(csv.DictReader(io.StringIO(data.decode())))
    workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    try:
        records = workbook.active.values
        header = next(records)
        return [dict(zip(header, row)) for row in records]
    finally:
        workbook.close()


class IssueExportTests(TransactionTestCase):
    def setUp(self):
        self.user = User.objects.create(
            username="alex", email="exporter@example.org", first_name="Alex"
        )
        self.ws = Workspace.objects.create(
            name="Workspace", slug="export", owner=self.user
        )
        WorkspaceMember.objects.create(
            workspace=self.ws, member=self.user, role=20
        )
        self.project = self.make_project("APP")
        self.url = reverse("export-issues", kwargs={"slug": self.ws.slug})
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def make_project(self, identifier):
        project = Project.objects.create(
            workspace=self.ws, name=identifier, identifier=identifier
        )
        ProjectMember.objects.create(project=project, member=self.user)
        return project

    def test_large_export_runs_after_request_and_delivers_download(self):
        Issue.objects.bulk_create(
            (
                Issue(
                    workspace=self.ws,
                    project=self.project,
                    sequence_id=n,
                    name=f"Issue {n}",
                )
                for n in range(1, 10002)
            ),
            batch_size=500,
        )
        # No worker is running yet. A real Redis message must outlive the request.
        jobs = []
        for provider in ("csv", "json", "xlsx"):
            response = self.client.post(
                self.url, {"provider": provider}, format="json"
            )
            self.assertEqual(response.status_code, 200)
            job = ExporterHistory.objects.get(pk=response.data["id"])
            self.assertEqual(job.status, "queued")
            jobs.append(job)

        with object_store(), start_worker(
            app, pool="solo", perform_ping_check=False
        ):
            deadline = time.monotonic() + 90
            while (
                time.monotonic() < deadline
                and ExporterHistory.objects.exclude(
                    status__in=("completed", "failed")
                ).exists()
            ):
                time.sleep(0.1)
            history = self.client.get(
                self.url, {"per_page": "10", "cursor": "10:0:0"}
            )
            self.assertEqual(history.status_code, 200)
            links = {
                record["provider"]: record["url"]
                for record in history.data["results"]
            }
            for job in jobs:
                with self.subTest(provider=job.provider):
                    job.refresh_from_db()
                    self.assertEqual(job.status, "completed", job.reason)
                    link = links[job.provider]
                    self.assertEqual(link, job.url)
                    self.assertIn("X-Amz-Signature=", link)
                    with urlopen(link, timeout=5) as download, ZipFile(
                        io.BytesIO(download.read())
                    ) as archive:
                        rows = read_rows(
                            archive.read(f"{self.ws.id}.{job.provider}"),
                            job.provider,
                        )
                    self.assertEqual(
                        [row["ID"] for row in rows],
                        [f"APP-{n}" for n in range(1, 10002)],
                    )

    def test_formats_split_empty_project_and_preserve_related_values(self):
        empty = self.make_project("EMPTY")
        issue = Issue.objects.create(project=self.project, name="=literal")
        second = User.objects.create(
            username="jo", email="other@example.org", first_name="Jo"
        )
        for user in [self.user, second]:
            IssueAssignee.objects.create(
                issue=issue, project=self.project, assignee=user
            )
        for name in ["bug", "bugfix"]:
            label = Label.objects.create(project=self.project, name=name)
            IssueLabel.objects.create(
                issue=issue, project=self.project, label=label
            )
        for provider in ("csv", "json", "xlsx"):
            with self.subTest(provider=provider):
                job = ExporterHistory(
                    workspace=self.ws,
                    initiated_by=self.user,
                    provider=provider,
                    project=[self.project.id, empty.id],
                )
                buf = io.BytesIO()
                write_archive(buf, job, multiple=True)
                with ZipFile(buf) as archive:
                    for project in [self.project, empty]:
                        data = archive.read(f"{project.id}.{provider}")
                        rows = read_rows(data, provider)
                        if project == empty:
                            self.assertEqual(rows, [])
                        else:
                            self.assertEqual(len(rows), 1)
                            self.assertEqual(rows[0]["Name"], "=literal")
                            self.assertEqual(
                                set(rows[0]["Assignee"].split(", ")),
                                {"Alex", "Jo"},
                            )
                            self.assertEqual(rows[0]["Labels"], "bug, bugfix")

    def test_invalid_or_inaccessible_request_creates_no_job(self):
        ProjectMember.objects.update(is_active=False)
        for payload in [
            {"provider": "pdf"},
            {"provider": "csv", "project": ["invalid"]},
            {"provider": "json", "project": [str(self.project.pk)]},
        ]:
            self.assertEqual(
                self.client.post(self.url, payload, format="json").status_code,
                400,
            )
        self.assertFalse(ExporterHistory.objects.exists())

    def test_rollback_does_not_publish_and_revoked_membership_excludes_rows(
        self,
    ):
        with patch.object(issue_export_task, "delay") as publish:
            with transaction.atomic():
                response = self.client.post(
                    self.url, {"provider": "csv"}, format="json"
                )
                self.assertEqual(response.status_code, 200)
                transaction.set_rollback(True)
            publish.assert_not_called()
            self.assertFalse(ExporterHistory.objects.exists())

        Issue.objects.create(project=self.project, name="restricted")
        job = ExporterHistory(
            workspace=self.ws,
            project=[self.project.id],
            provider="json",
            initiated_by=self.user,
        )
        ProjectMember.objects.update(is_active=False)
        buf = io.BytesIO()
        write_archive(buf, job, multiple=False)
        with ZipFile(buf) as archive:
            self.assertEqual(
                json.loads(archive.read(f"{self.ws.id}.json")), []
            )

    def test_failed_publish_and_worker_redelivery(self):
        with patch.object(
            issue_export_task, "delay", side_effect=OperationalError("offline")
        ):
            response = self.client.post(
                self.url, {"provider": "json"}, format="json"
            )
        self.assertEqual(response.status_code, 503)
        job = ExporterHistory.objects.get()
        self.assertEqual(job.status, "failed")
        args = (
            job.provider,
            self.ws.pk,
            job.project,
            job.token,
            False,
            self.ws.slug,
        )
        with patch(
            "plane.bgtasks.export_task.upload_archive",
            side_effect=OSError("storage unavailable"),
        ):
            with self.assertRaises(OSError):
                issue_export_task.run(*args)
        job.refresh_from_db()
        self.assertEqual(
            (job.status, job.reason), ("failed", "storage unavailable")
        )
        with patch(
            "plane.bgtasks.export_task.upload_archive",
            return_value="https://test.invalid/file",
        ) as upload:
            issue_export_task.run(*args)
            issue_export_task.run(*args)
            self.assertEqual(upload.call_count, 1)
        job.refresh_from_db()
        self.assertEqual((job.status, job.reason), ("completed", ""))

    def test_concurrent_delivery_uploads_once(self):
        job = ExporterHistory.objects.create(
            workspace=self.ws,
            project=[self.project.id],
            provider="json",
            initiated_by=self.user,
        )
        args = (
            job.provider,
            self.ws.pk,
            job.project,
            job.token,
            False,
            self.ws.slug,
        )
        uploading, release = threading.Event(), threading.Event()

        def slow_upload(*_):
            uploading.set()
            if not release.wait(timeout=10):
                raise TimeoutError("upload was not released")
            return "https://test.invalid/complete"

        def run_worker():
            try:
                issue_export_task.run(*args)
            finally:
                connections.close_all()

        with patch(
            "plane.bgtasks.export_task.upload_archive", side_effect=slow_upload
        ) as upload:
            with ThreadPoolExecutor(max_workers=1) as executor:
                first = executor.submit(run_worker)
                try:
                    self.assertTrue(uploading.wait(timeout=5))
                    issue_export_task.run(*args)
                finally:
                    release.set()
                first.result(timeout=5)
            self.assertEqual(upload.call_count, 1)
        job.refresh_from_db()
        self.assertEqual(job.status, "completed")

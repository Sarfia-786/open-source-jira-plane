"""Run explicitly with the disposable MinIO and proxy from CI."""

from datetime import timedelta
from io import BytesIO
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import requests
from botocore.compat import get_current_datetime
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from rest_framework.test import APIClient, APITestCase

from plane.db.models import (
    Issue,
    Project,
    ProjectMember,
    User,
    Workspace,
    WorkspaceMember,
)
from plane.utils.porters.storage import upload_archive


class PrivateBucketContract(APITestCase):
    def setUp(self):
        # Refuse to configure a real installation if run outside the CI stack.
        self.assertTrue(settings.USE_MINIO)
        self.assertEqual(
            settings.AWS_S3_ENDPOINT_URL, "http://127.0.0.1:19000"
        )
        self.assertEqual(settings.WEB_URL, "http://127.0.0.1:18080")
        self.assertEqual(settings.AWS_STORAGE_BUCKET_NAME, "uploads")
        call_command("create_bucket")
        self.owner = User.objects.create(
            username="owner", email="owner@example.org"
        )
        self.workspace = Workspace.objects.create(
            name="Team", slug="team", owner=self.owner
        )
        self.membership = WorkspaceMember.objects.create(
            workspace=self.workspace, member=self.owner, role=20
        )
        self.client.force_login(self.owner)
        self.viewer = User.objects.create(
            username="viewer", email="viewer@example.org"
        )
        self.teammate = APIClient()
        self.teammate.force_login(self.viewer)

    def assert_private(self, link, content, lifetime):
        self.assertTrue(link.startswith(settings.WEB_URL + "/uploads/"))
        parsed = urlsplit(link)
        for origin in (settings.AWS_S3_ENDPOINT_URL, settings.WEB_URL):
            with self.subTest(origin=origin):
                unsigned = requests.get(
                    origin + parsed.path, timeout=10, allow_redirects=False
                )
                self.assertEqual(unsigned.status_code, 403)
        self.assertEqual(
            parse_qs(parsed.query)["X-Amz-Expires"], [str(lifetime)]
        )
        response = requests.get(link, timeout=10, allow_redirects=False)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, content)

    def upload(self, path, filename, content):
        upload = self.client.post(
            path, {"asset": SimpleUploadedFile(filename, content)}
        )
        self.assertEqual(upload.status_code, 201, upload.data)
        url = upload.data["asset"]
        self.assertTrue(url.startswith(settings.WEB_URL + "/api/assets/"))
        self.assertFalse(urlsplit(url).query)
        self.assertEqual(APIClient().get(url).status_code, 401)
        return upload.data

    def assert_download(self, client, url, content):
        download = client.get(url)
        self.assertEqual(download.status_code, 302)
        self.assertIn("no-store", download["Cache-Control"])
        self.assert_private(download["Location"], content, 300)

    def test_private_files_and_exports(self):
        call_command("create_bucket")
        url = self.upload(
            "/api/workspaces/team/file-assets/", "my file.png", b"image"
        )["asset"]
        self.assert_download(self.client, url, b"image")
        self.membership.is_active = False
        self.membership.save()
        self.assertEqual(self.client.get(url).status_code, 404)
        link = upload_archive(BytesIO(b"archive"), "exports/my file.zip")
        self.assert_private(link, b"archive", 604800)

    def test_avatar_is_shared_only_while_current_and_in_the_same_workspace(
        self,
    ):
        url = self.upload("/api/users/file-assets/", "avatar.png", b"avatar")[
            "asset"
        ]
        self.assert_download(self.client, url, b"avatar")
        saved = self.client.patch(
            "/api/users/me/", {"avatar": url}, format="json"
        )
        self.assertEqual(saved.status_code, 200, saved.data)
        self.assertEqual(self.teammate.get(url).status_code, 404)
        membership = WorkspaceMember.objects.create(
            workspace=self.workspace, member=self.viewer
        )
        self.assert_download(self.teammate, url, b"avatar")
        membership.delete()
        self.assertEqual(self.teammate.get(url).status_code, 404)

    @patch("plane.app.views.issue.issue_activity.delay")
    def test_attachment_requires_project_access_and_a_fresh_signature(
        self, activity
    ):
        project = Project.objects.create(
            workspace=self.workspace, name="One", identifier="ONE"
        )
        ProjectMember.objects.create(
            project=project, member=self.owner, role=20
        )
        issue = Issue.objects.create(project=project, name="Private")
        path = f"/api/workspaces/team/projects/{project.id}/issues/{issue.id}/issue-attachments/"
        uploaded = self.upload(path, "résumé 1.pdf", b"attachment")
        url = uploaded["asset"]
        WorkspaceMember.objects.create(
            workspace=self.workspace, member=self.viewer
        )
        self.assertEqual(self.teammate.get(url).status_code, 404)
        member = ProjectMember.objects.create(
            project=project, member=self.viewer
        )
        self.assertEqual(self.teammate.get(path).data[0]["asset"], url)
        self.assert_download(self.teammate, url, b"attachment")

        # Backdate just the signing clock. MinIO uses its real clock and
        # validates the unmodified signature and the five-minute lifetime.
        earlier = get_current_datetime() - timedelta(minutes=10)
        with patch("botocore.auth.get_current_datetime", return_value=earlier):
            stale = self.teammate.get(url)
        self.assertEqual(stale.status_code, 302)
        expired = requests.get(
            stale["Location"], timeout=10, allow_redirects=False
        )
        self.assertEqual(expired.status_code, 403)
        self.assertIn(b"expired", expired.content.lower())
        self.assert_download(self.teammate, url, b"attachment")
        member.is_active = False
        member.save()
        self.assertEqual(self.teammate.get(url).status_code, 404)
        removed = self.client.delete(f"{path}{uploaded['id']}/")
        self.assertEqual(removed.status_code, 204)
        self.assertEqual(self.client.get(url).status_code, 404)

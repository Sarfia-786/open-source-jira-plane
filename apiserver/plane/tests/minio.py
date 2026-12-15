"""Run explicitly with the disposable MinIO and proxy from CI."""

from io import BytesIO
from urllib.parse import parse_qs, urlsplit

import requests
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from rest_framework.test import APIClient, APITestCase

from plane.db.models import User, Workspace, WorkspaceMember
from plane.utils.porters.storage import upload_archive


class PrivateBucketContract(APITestCase):
    def assert_private(self, link, content, lifetime):
        self.assertTrue(link.startswith(settings.WEB_URL + "/uploads/"))
        unsigned = link.split("?")[0]
        self.assertEqual(requests.get(unsigned, timeout=10).status_code, 403)
        self.assertEqual(
            parse_qs(urlsplit(link).query)["X-Amz-Expires"], [str(lifetime)]
        )
        response = requests.get(link, timeout=10)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, content)

    def test_private_files_and_exports(self):
        # Refuse to configure a real installation if run outside the CI stack.
        self.assertTrue(settings.USE_MINIO)
        self.assertEqual(settings.AWS_S3_ENDPOINT_URL, "http://127.0.0.1:19000")
        self.assertEqual(settings.WEB_URL, "http://127.0.0.1:18080")
        self.assertEqual(settings.AWS_STORAGE_BUCKET_NAME, "uploads")
        call_command("create_bucket")
        call_command("create_bucket")
        owner = User.objects.create(username="owner", email="owner@example.org")
        workspace = Workspace.objects.create(name="Team", slug="team", owner=owner)
        member = WorkspaceMember.objects.create(
            workspace=workspace, member=owner, role=20
        )
        self.client.force_login(owner)
        upload = self.client.post(
            "/api/workspaces/team/file-assets/",
            {
                "asset": SimpleUploadedFile(
                    "my file.png", b"image", content_type="image/png"
                )
            },
        )
        self.assertEqual(upload.status_code, 201)
        url = upload.data["asset"]
        self.assertEqual(APIClient().get(url).status_code, 401)
        download = self.client.get(url)
        self.assertEqual(download.status_code, 302)
        self.assert_private(download["Location"], b"image", 300)
        member.is_active = False
        member.save()
        self.assertEqual(self.client.get(url).status_code, 404)
        link = upload_archive(BytesIO(b"archive"), "exports/my file.zip")
        self.assert_private(link, b"archive", 604800)

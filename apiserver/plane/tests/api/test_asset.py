import json
from importlib import import_module
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from botocore.exceptions import ClientError
from django.apps import apps
from django.core.files.storage import default_storage, storages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.db import connection
from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIClient, APITestCase

from plane.db.models import (
    FileAsset,
    Issue,
    IssueAttachment,
    Project,
    ProjectMember,
    User,
    Workspace,
    WorkspaceMember,
)
from plane.utils.storage import (
    AssetStorage,
    browser_download_url,
    signed_download_url,
)

WEB = "https://plane.example.org:8443"
INTERNAL = "http://plane-minio:9000"
BUCKET = "private-files"
STORAGE = {
    "default": {"BACKEND": "plane.utils.storage.AssetStorage"},
    "downloads": {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {"endpoint_url": INTERNAL, "addressing_style": "path"},
    },
}


def upload(name="photo.png"):
    return SimpleUploadedFile(name, b"private file", content_type="image/png")


@override_settings(
    WEB_URL=WEB,
    USE_MINIO=True,
    STORAGES=STORAGE,
    AWS_STORAGE_BUCKET_NAME=BUCKET,
    AWS_ACCESS_KEY_ID="test-key",
    AWS_SECRET_ACCESS_KEY="test-secret",
)
class AssetTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create(
            username="owner", email="owner@example.org"
        )
        self.other = User.objects.create(
            username="other", email="other@example.org"
        )
        self.workspace = Workspace.objects.create(
            name="Test", slug="team", owner=self.owner
        )
        self.membership = WorkspaceMember.objects.create(
            workspace=self.workspace, member=self.owner, role=20
        )
        self.client.force_login(self.owner)
        # Stub only the network writes. Use real keys, serializers and SigV4.
        for name, value in (
            ("exists", lambda *args: False),
            ("_save", lambda _, key, file: key),
        ):
            stub = patch.object(AssetStorage, name, value)
            stub.start()
            self.addCleanup(stub.stop)

    def assert_download(self, client, url, disposition="inline"):
        self.assertTrue(url.startswith(WEB + "/api/assets/"))
        self.assertNotIn("?", url)
        response = client.get(url)
        self.assertEqual(response.status_code, 302, response)
        self.assertIn("no-store", response["Cache-Control"])
        signed = urlsplit(response["Location"])
        self.assertEqual(signed.netloc, urlsplit(WEB).netloc)
        self.assertEqual(
            signed.path,
            urlsplit(url).path.replace("/api/assets/", f"/{BUCKET}/"),
        )
        query = parse_qs(signed.query)
        self.assertEqual(query["X-Amz-Expires"], ["300"])
        self.assertEqual(query["X-Amz-Algorithm"], ["AWS4-HMAC-SHA256"])
        self.assertIn("X-Amz-Signature", query)
        self.assertEqual(query["response-content-disposition"], [disposition])
        self.assertEqual(
            query["response-cache-control"], ["private, no-store"]
        )

    def test_workspace_image_rechecks_membership_and_soft_delete(self):
        path = "/api/workspaces/team/file-assets/"
        result = self.client.post(
            path, {"asset": upload(), "is_deleted": True}
        )
        self.assertEqual(result.status_code, 201, result.data)
        url = result.data["asset"]
        key = FileAsset.objects.get().asset.name
        detail = f"/api/workspaces/file-assets/{key}/"
        self.assertEqual(self.client.get(detail).data["data"][0]["asset"], url)
        self.assert_download(self.client, url)
        self.assertEqual(APIClient().get(url).status_code, 401)
        outsider = APIClient()
        outsider.force_authenticate(self.other)
        self.assertEqual(
            outsider.post(path, {"asset": upload()}).status_code, 404
        )
        self.assertEqual(outsider.get(url).status_code, 404)
        self.assertEqual(outsider.delete(detail).status_code, 404)
        self.assertEqual(self.client.delete(detail).status_code, 204)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(outsider.post(detail + "restore/").status_code, 404)
        self.assertEqual(
            self.client.post(detail + "restore/").status_code, 204
        )
        self.assert_download(self.client, url)
        self.membership.is_active = False
        self.membership.save()
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_workspace_asset_access_requires_a_recognized_role(self):
        path = "/api/workspaces/team/file-assets/"
        result = self.client.post(path, {"asset": upload()})
        self.assertEqual(result.status_code, 201)
        url = result.data["asset"]
        detail = f"/api/workspaces/file-assets/{FileAsset.objects.get().asset.name}/"
        self.membership.role = 0
        self.membership.save()
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.delete(detail).status_code, 404)
        self.assertEqual(
            self.client.post(path, {"asset": upload()}).status_code, 404
        )

    def test_avatar_changes_and_removal_revoke_new_links(self):
        WorkspaceMember.objects.create(
            workspace=self.workspace, member=self.other
        )
        teammate = APIClient()
        teammate.force_login(self.other)
        path = "/api/users/file-assets/"
        first = self.client.post(path, {"asset": upload("first.png")}).data[
            "asset"
        ]
        second = self.client.post(path, {"asset": upload("second.png")}).data[
            "asset"
        ]
        for avatar in (first, second):
            saved = self.client.patch(
                "/api/users/me/", {"avatar": avatar}, format="json"
            )
            self.assertEqual(saved.status_code, 200, saved.data)
            self.assert_download(teammate, avatar)
        self.assertEqual(teammate.get(first).status_code, 404)
        detail = f"{path}{urlsplit(second).path.rsplit('/', 1)[-1]}/"
        self.assertEqual(self.client.delete(detail).status_code, 204)
        self.assertEqual(teammate.get(second).status_code, 404)
        self.assertEqual(self.client.get(second).status_code, 404)

    def test_collection_and_detail_routes_only_accept_supported_methods(self):
        for path in (
            "/api/users/file-assets/",
            "/api/workspaces/team/file-assets/",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 405)
                self.assertEqual(self.client.delete(path).status_code, 405)
        for path in (
            "/api/users/file-assets/user-photo.png/",
            f"/api/workspaces/file-assets/{self.workspace.pk}/photo.png/",
        ):
            with self.subTest(path=path):
                self.assertEqual(
                    self.client.post(path, {"asset": upload()}).status_code,
                    405,
                )

    def test_avatar_cookie_and_current_teammates_only(self):
        result = self.client.post(
            "/api/users/file-assets/",
            {"asset": upload(), "workspace": str(self.workspace.pk)},
        )
        self.assertEqual(result.status_code, 201, result.data)
        self.assertIsNone(result.data["workspace"])
        url = result.data["asset"]
        browser = APIClient(enforce_csrf_checks=True)
        browser.force_login(self.owner)
        self.assert_download(browser, url)
        detail = (
            f"/api/users/file-assets/{FileAsset.objects.get().asset.name}/"
        )
        self.assertEqual(browser.delete(detail).status_code, 403)
        browser.logout()
        browser.cookies["accessToken"] = "retired-credential"
        self.assertEqual(browser.get(url).status_code, 401)
        self.client.force_authenticate(self.other)
        membership = WorkspaceMember.objects.create(
            workspace=self.workspace, member=self.other
        )
        self.assertEqual(self.client.get(url).status_code, 404)
        User.objects.filter(pk=self.owner.pk).update(avatar=url)
        self.assert_download(self.client, url)
        self.assertEqual(self.client.delete(detail).status_code, 404)
        membership.delete()
        self.assertEqual(self.client.get(url).status_code, 404)

    @patch("plane.app.views.issue.issue_activity.delay")
    def test_attachment_requires_active_project_and_workspace(self, activity):
        project = Project.objects.create(
            workspace=self.workspace, name="One", identifier="ONE"
        )
        member = ProjectMember.objects.create(
            project=project, member=self.owner, role=20
        )
        issue = Issue.objects.create(project=project, name="Private")
        path = f"/api/workspaces/team/projects/{project.id}/issues/{issue.id}/issue-attachments/"
        response = self.client.post(path, {"asset": upload("unsafe.html")})
        self.assertEqual(response.status_code, 201, response.data)
        url = response.data["asset"]
        self.assertEqual(self.client.get(path).data[0]["asset"], url)
        self.assertEqual(self.client.delete(path).status_code, 405)
        detail = f"{path}{response.data['id']}/"
        self.assertEqual(self.client.get(detail).status_code, 405)
        self.assertEqual(
            self.client.post(detail, {"asset": upload()}).status_code, 405
        )
        self.assert_download(self.client, url, "attachment")
        self.assertEqual(APIClient().get(url).status_code, 401)
        WorkspaceMember.objects.create(
            workspace=self.workspace, member=self.other
        )
        teammate = APIClient()
        teammate.force_authenticate(self.other)
        self.assertEqual(teammate.get(url).status_code, 404)
        project_member = ProjectMember.objects.create(
            project=project, member=self.other
        )
        self.assert_download(teammate, url, "attachment")
        ProjectMember.objects.filter(pk=project_member.pk).update(role=0)
        self.assertEqual(teammate.get(path).status_code, 403)
        self.assertEqual(teammate.get(url).status_code, 404)
        ProjectMember.objects.filter(pk=project_member.pk).update(role=10)
        self.assert_download(teammate, url, "attachment")

        other = Project.objects.create(
            workspace=self.workspace, name="Two", identifier="TWO"
        )
        other_issue = Issue.objects.create(project=other, name="Other")
        ProjectMember.objects.filter(pk=project_member.pk).update(
            workspace=Workspace.objects.create(
                name="Other", slug="unrelated", owner=self.other
            )
        )
        self.assertEqual(teammate.get(path).status_code, 403)
        self.assertEqual(teammate.get(url).status_code, 404)
        wrong = path.replace(str(issue.id), str(other_issue.id))
        self.assertEqual(
            self.client.post(wrong, {"asset": upload()}).status_code, 404
        )
        self.assertEqual(
            self.client.delete(wrong + f"{response.data['id']}/").status_code,
            404,
        )
        self.assertEqual(IssueAttachment.objects.count(), 1)
        member.is_active = False
        member.save()
        self.assertEqual(self.client.get(url).status_code, 404)
        self.membership.is_active = False
        self.membership.save()
        self.assertEqual(self.client.get(path).status_code, 403)

    def test_proxy_preserves_the_signature_and_escaped_path(self):
        key = "team/a file + #1.png"
        internal = storages["downloads"].url(key)
        self.assertTrue(internal.startswith(INTERNAL + "/"))
        public = browser_download_url(internal)
        self.assertIn("a%20file%20%2B%20%231.png", public)
        self.assertEqual(public.replace(WEB, INTERNAL, 1), internal)

    def test_arbitrary_keys_are_not_signed(self):
        for key in (
            "unknown.png",
            "team/export-secret.zip",
            "static/project-cover/../secret",
        ):
            self.assertEqual(
                self.client.get("/api/assets/" + key).status_code, 404
            )
        self.assert_download(
            self.client, default_storage.url("static/project-cover/test.jpg")
        )

    def test_migrates_legacy_images_without_touching_external_urls(self):
        key = f"{self.workspace.pk}/{'a' * 32}-image.png"
        old = f"{WEB}/{BUCKET}/{key}"
        new = default_storage.url(key)
        external = "https://external.example.org/" + key
        avatar = "user-" + "b" * 32 + "-avatar.jpg"
        self.owner.avatar = (
            f"https://{BUCKET}.s3.eu-west-1.amazonaws.com/{avatar}"
        )
        self.owner.cover_image = external
        self.owner.save()
        project = Project.objects.create(
            workspace=self.workspace, name="One", identifier="ONE"
        )
        issue = Issue.objects.create(
            project=project,
            name="Embed",
            description={"src": old},
            description_html=f'<img src="{old}"><img src="{old}">',
        )
        migration = import_module(
            "plane.db.migrations.0061_private_asset_urls"
        )
        migration.migrate_urls(apps, Mock(connection=connection))
        self.owner.refresh_from_db()
        issue.refresh_from_db()
        self.assertEqual(self.owner.avatar, default_storage.url(avatar))
        self.assertEqual(self.owner.cover_image, external)
        self.assertEqual(issue.description, {"src": new})
        self.assertEqual(issue.description_html.count(new), 2)


@override_settings(AWS_STORAGE_BUCKET_NAME=BUCKET, USE_MINIO=True)
class BucketTests(SimpleTestCase):
    def setUp(self):
        storage = patch(
            "plane.db.management.commands.create_bucket.default_storage"
        )
        self.client = storage.start().connection.meta.client
        self.addCleanup(storage.stop)
        self.legacy = {
            "Effect": "Allow",
            "Principal": "*",
            "Action": ["s3:GetObject"],
            "Resource": [f"arn:aws:s3:::{BUCKET}/*"],
        }

    def policy(self, *statements):
        self.client.get_bucket_policy.return_value = {
            "Policy": json.dumps({"Statement": statements})
        }

    @override_settings(USE_MINIO=False, AWS_REGION="eu-west-1")
    def test_new_s3_bucket_blocks_historical_public_acls(self):
        self.client.head_bucket.side_effect = ClientError(
            {"Error": {"Code": "404"}}, "HeadBucket"
        )
        self.client.get_bucket_policy.side_effect = ClientError(
            {"Error": {"Code": "NoSuchBucketPolicy"}}, "GetBucketPolicy"
        )
        call_command("create_bucket")
        self.client.create_bucket.assert_called_once_with(
            Bucket=BUCKET,
            CreateBucketConfiguration={"LocationConstraint": "eu-west-1"},
        )
        flags = self.client.put_public_access_block.call_args.kwargs[
            "PublicAccessBlockConfiguration"
        ]
        self.assertEqual(
            flags,
            {
                "BlockPublicAcls": True,
                "IgnorePublicAcls": True,
                "BlockPublicPolicy": True,
                "RestrictPublicBuckets": True,
            },
        )
        self.client.put_bucket_policy.assert_not_called()

    def test_upgrade_removes_only_legacy_anonymous_grants(self):
        self.policy(self.legacy)
        call_command("create_bucket")
        self.client.delete_bucket_policy.assert_called_once_with(Bucket=BUCKET)
        self.client.put_public_access_block.assert_not_called()
        named = dict(
            self.legacy, Principal={"AWS": "arn:aws:iam::123456789012:root"}
        )
        self.policy(dict(self.legacy, Principal={"AWS": ["*"]}), named)
        call_command("create_bucket")
        updated = json.loads(
            self.client.put_bucket_policy.call_args.kwargs["Policy"]
        )
        self.assertEqual(updated["Statement"], [named])

    def test_custom_public_grant_or_access_error_stops_startup(self):
        self.policy(dict(self.legacy, Action="s3:*"))
        with self.assertRaises(CommandError):
            call_command("create_bucket")
        self.client.head_bucket.side_effect = ClientError(
            {"Error": {"Code": "403"}}, "HeadBucket"
        )
        with self.assertRaises(CommandError):
            call_command("create_bucket")
        self.client.create_bucket.assert_not_called()
        self.client.delete_bucket_policy.assert_not_called()
        self.client.put_bucket_policy.assert_not_called()

    @override_settings(
        USE_MINIO=False,
        AWS_S3_ENDPOINT_URL=None,
        AWS_S3_REGION_NAME="eu-west-1",
        AWS_ACCESS_KEY_ID="test-key",
        AWS_SECRET_ACCESS_KEY="test-secret",
        STORAGES={"downloads": {"BACKEND": "storages.backends.s3.S3Storage"}},
    )
    def test_s3_signs_private_objects_in_configured_region(self):
        self.assertIsNone(storages["downloads"].default_acl)
        url = urlsplit(signed_download_url("team/my file.txt"))
        self.assertEqual(url.netloc, "s3.eu-west-1.amazonaws.com")
        self.assertEqual(url.path, f"/{BUCKET}/team/my%20file.txt")
        self.assertIn(
            "/eu-west-1/s3/", parse_qs(url.query)["X-Amz-Credential"][0]
        )

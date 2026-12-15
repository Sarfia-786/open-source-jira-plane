import os
from unittest.mock import Mock, patch

import requests
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import override_settings
from rest_framework.test import APITestCase

from plane.db.models import (
    AIProviderSetting,
    APIActivityLog,
    Project,
    ProjectMember,
    User,
    Workspace,
    WorkspaceMember,
)
from plane.license.models import InstanceConfiguration
from plane.license.utils.encryption import decrypt_data, encrypt_data


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
    SKIP_ENV_VAR=False,
)
class AIProviderTests(APITestCase):
    personal = "/api/users/me/ai-provider/"
    shared = "/api/workspaces/studio/ai-provider/"
    prompt = {"task": "Summarize", "prompt": "Work in progress"}
    config = {"provider": "openai", "api_key": "test-secret"}

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(
            username="alice", email="alice@example.com", display_name="Alice"
        )
        cls.other = User.objects.create(
            username="bob", email="bob@example.com", display_name="Bob"
        )
        cls.workspace = Workspace.objects.create(
            name="Studio", slug="studio", owner=cls.user
        )
        cls.membership = WorkspaceMember.objects.create(
            workspace=cls.workspace, member=cls.user, role=20
        )
        WorkspaceMember.objects.create(
            workspace=cls.workspace, member=cls.other, role=15
        )
        cls.project = Project.objects.create(
            workspace=cls.workspace, name="Alpha", identifier="ALP", network=0
        )
        cls.project_member = ProjectMember.objects.create(
            project=cls.project, member=cls.user, role=20
        )
        ProjectMember.objects.create(project=cls.project, member=cls.other, role=15)
        cls.assistant = (
            f"/api/workspaces/studio/projects/{cls.project.pk}/ai-assistant/"
        )

    def setUp(self):
        cache.clear()
        self.client.force_authenticate(self.user)
        self.enterContext(
            patch.dict(os.environ, OPENAI_API_KEY="", GPT_ENGINE="legacy-model")
        )
        self.send = self.enterContext(
            patch("plane.app.views.external.providers.requests.post")
        )
        self.send.return_value = Mock(status_code=200)
        self.reply({"choices": [{"message": {"content": "OK"}}]})

    def reply(self, json):
        self.send.return_value.json.return_value = json

    def save(self, url, provider="openai", key="test-secret", **fields):
        res = self.client.put(
            url, {"provider": provider, "api_key": key, **fields}, format="json"
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertNotIn(key, str(res.data))
        return res.data["configuration"]

    def ask(self, **fields):
        return self.client.post(
            self.assistant, {**self.prompt, **fields}, format="json"
        )

    def test_openai_contract_and_safe_html(self):
        self.save(self.shared, model="project-model")
        self.reply({"choices": [{"message": {"content": " <img src=x> &\nLine 2 "}}]})
        res = self.ask()
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["response"], "<img src=x> &\nLine 2")
        self.assertEqual(
            res.data["response_html"], "&lt;img src=x&gt; &amp;<br/>Line 2"
        )
        self.assertEqual(res.data["project_detail"]["identifier"], "ALP")
        self.assertEqual(res.data["workspace_detail"]["slug"], "studio")
        (url,) = self.send.call_args.args
        kw = self.send.call_args.kwargs
        self.assertEqual(url, "https://api.openai.com/v1/chat/completions")
        self.assertEqual(kw["headers"]["Authorization"], "Bearer test-secret")
        self.assertEqual(kw["json"]["model"], "project-model")
        self.assertEqual(
            kw["json"]["messages"],
            [{"role": "user", "content": "Summarize\nWork in progress"}],
        )
        self.assertFalse(kw["allow_redirects"])
        self.assertGreater(kw["timeout"][1], 0)

    def test_anthropic_personal_writing(self):
        self.save(self.personal, "anthropic", model="my-claude")
        self.reply(
            {
                "content": [
                    {"type": "thinking"},
                    {"type": "text", "text": "Hello"},
                    {"type": "text", "text": "World"},
                ]
            }
        )
        res = self.client.post(
            self.assistant, {"task": "Write a greeting"}, format="json"
        )
        self.assertEqual(res.data["response"], "Hello\nWorld")
        (url,) = self.send.call_args.args
        kw = self.send.call_args.kwargs
        self.assertEqual(url, "https://api.anthropic.com/v1/messages")
        self.assertEqual(kw["headers"]["x-api-key"], "test-secret")
        self.assertIn("anthropic-version", kw["headers"])
        self.assertEqual(kw["json"]["model"], "my-claude")
        self.assertEqual(kw["json"]["messages"][0]["content"], "Write a greeting\n")
        self.assertGreater(kw["json"]["max_tokens"], 0)

    def test_gemini_workspace_summary(self):
        self.save(self.shared, "gemini", model="gemini-demo")
        self.client.force_authenticate(self.other)
        self.reply(
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"thought": True, "text": "hidden"},
                                {"text": "Summary"},
                            ]
                        }
                    }
                ]
            }
        )
        self.assertEqual(self.ask().data["response"], "Summary")
        (url,) = self.send.call_args.args
        kw = self.send.call_args.kwargs
        self.assertEqual(
            url,
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-demo:generateContent",
        )
        self.assertEqual(kw["headers"]["x-goog-api-key"], "test-secret")
        self.assertEqual(
            kw["json"]["contents"][0]["parts"],
            [{"text": "Summarize\nWork in progress"}],
        )

    def test_precedence_removal_and_legacy_fallback(self):
        os.environ["OPENAI_API_KEY"] = "instance-key"
        self.save(self.shared, "gemini")
        self.save(self.personal, "anthropic")

        def current():
            return self.client.get(self.assistant).data["configuration"]

        self.assertEqual(current()["source"], "personal")
        self.client.force_authenticate(self.other)
        self.assertIsNone(self.client.get(self.personal).data["configuration"])
        self.assertEqual(current()["source"], "workspace")
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.delete(self.personal).status_code, 204)
        self.assertEqual(current()["provider"], "gemini")
        self.assertEqual(self.client.delete(self.shared).status_code, 204)
        self.assertEqual(
            current(),
            {"provider": "openai", "model": "legacy-model", "source": "instance"},
        )
        self.assertEqual(self.ask().status_code, 200)
        self.assertEqual(
            self.send.call_args.kwargs["headers"]["Authorization"],
            "Bearer instance-key",
        )

    def test_settings_are_encrypted_scoped_and_never_logged(self):
        self.client.credentials(HTTP_X_API_KEY="activity-log-test")
        self.save(
            self.personal, user=str(self.other.pk), workspace=str(self.workspace.pk)
        )
        self.save(self.personal, key="replacement-key")
        saved = AIProviderSetting.objects.get()
        self.assertEqual(saved.user, self.user)
        self.assertIsNone(saved.workspace_id)
        self.assertNotIn("replacement-key", saved.encrypted_key)
        self.assertEqual(decrypt_data(saved.encrypted_key), "replacement-key")
        for url in (self.personal, self.assistant):
            self.assertNotIn("replacement-key", str(self.client.get(url).data))
        self.assertEqual(self.ask().status_code, 200)
        self.assertFalse(APIActivityLog.objects.exists())

    def test_no_ambiguous_database_ownership(self):
        for owners in ({}, {"user": self.user, "workspace": self.workspace}):
            with self.assertRaises(IntegrityError), transaction.atomic():
                AIProviderSetting.objects.create(
                    provider="openai", model="m", encrypted_key="cipher", **owners
                )

    def test_only_active_workspace_admin_can_manage(self):
        self.save(self.shared)
        for changes in ({"role": 15}, {"role": 20, "is_active": False}):
            WorkspaceMember.objects.filter(pk=self.membership.pk).update(**changes)
            self.assertEqual(self.client.get(self.shared).status_code, 403)
            self.assertEqual(
                self.client.put(self.shared, self.config, format="json").status_code,
                403,
            )
            self.assertEqual(self.client.delete(self.shared).status_code, 403)
        self.assertTrue(AIProviderSetting.objects.exists())

    def test_workspace_role_limits_generation(self):
        self.save(self.shared)
        self.client.force_authenticate(self.other)
        for role in (10, 5):
            WorkspaceMember.objects.filter(
                workspace=self.workspace, member=self.other
            ).update(role=role)
            self.assertEqual(self.ask().status_code, 403)
        self.send.assert_not_called()

    def test_project_and_workspace_access(self):
        self.save(self.personal)
        self.assertEqual(
            self.client.post(
                self.assistant.replace("studio", "other"), self.prompt
            ).status_code,
            403,
        )
        for changes in ({"role": 10}, {"role": 20, "is_active": False}):
            ProjectMember.objects.filter(pk=self.project_member.pk).update(**changes)
            self.assertEqual(self.ask().status_code, 403)
            self.assertEqual(self.client.get(self.assistant).status_code, 403)
        ProjectMember.objects.filter(pk=self.project_member.pk).update(is_active=True)
        WorkspaceMember.objects.filter(pk=self.membership.pk).update(is_active=False)
        self.assertEqual(self.ask().status_code, 403)
        self.client.force_authenticate(None)
        for url in (self.shared, self.personal, self.assistant):
            self.assertIn(self.client.get(url).status_code, (401, 403))
        self.send.assert_not_called()

    def test_missing_invalid_and_stale_settings_never_send(self):
        self.assertIsNone(self.client.get(self.assistant).data["configuration"])
        self.assertEqual(self.ask().status_code, 400)
        for bad in (
            {"provider": "other"},
            {"api_key": ""},
            {"api_key": "a\nb"},
            {"model": "../path"},
            {"model": "model?key=value"},
        ):
            self.assertEqual(
                self.client.put(
                    self.personal, {**self.config, **bad}, format="json"
                ).status_code,
                400,
            )
        self.save(self.personal)
        self.assertEqual(self.ask(task=" ").status_code, 400)
        self.assertEqual(self.ask(prompt="x" * 50001).status_code, 400)
        previous = self.client.get(self.assistant).data["configuration"]
        self.save(self.personal, "gemini")
        self.assertEqual(self.ask(expected=previous).status_code, 409)
        AIProviderSetting.objects.update(encrypted_key="corrupt")
        self.assertEqual(self.ask().status_code, 503)
        self.send.assert_not_called()

    def test_provider_errors_are_redacted_and_never_fall_back(self):
        self.save(self.shared, "gemini")
        self.save(self.personal)
        for code, expected in [(302, 502), (401, 502), (429, 429), (500, 502)]:
            self.send.return_value.status_code = code
            self.send.return_value.text = "test-secret"
            res = self.ask()
            self.assertEqual(res.status_code, expected)
            self.assertNotIn("test-secret", str(res.data))
        self.send.return_value.status_code = 200
        for body in ({}, {"choices": []}, {"choices": [{"message": {"content": " "}}]}):
            self.reply(body)
            self.assertEqual(self.ask().status_code, 502)
        self.send.side_effect = requests.Timeout("test-secret")
        res = self.ask()
        self.assertEqual(res.status_code, 504)
        self.assertNotIn("test-secret", str(res.data))
        self.assertEqual(self.send.call_count, 8)
        self.assertTrue(
            all(
                call.args[0].startswith("https://api.openai.com/")
                for call in self.send.call_args_list
            )
        )

    @override_settings(SKIP_ENV_VAR=True)
    def test_legacy_env_defaults_and_instance_configuration(self):
        os.environ["OPENAI_API_KEY"] = "env-secret"
        self.assertEqual(self.ask().status_code, 200)
        self.assertEqual(
            self.send.call_args.kwargs["headers"]["Authorization"], "Bearer env-secret"
        )
        self.assertEqual(self.send.call_args.kwargs["json"]["model"], "legacy-model")
        InstanceConfiguration.objects.create(
            key="OPENAI_API_KEY",
            value=encrypt_data("instance-secret"),
            is_encrypted=True,
            category="OPENAI",
        )
        InstanceConfiguration.objects.create(
            key="GPT_ENGINE", value="instance-model", category="OPENAI"
        )
        self.assertEqual(self.ask().status_code, 200)
        self.assertEqual(
            self.send.call_args.kwargs["headers"]["Authorization"],
            "Bearer instance-secret",
        )
        self.assertEqual(self.send.call_args.kwargs["json"]["model"], "instance-model")

    def test_workspace_settings_do_not_cross_workspaces(self):
        self.save(self.shared)
        second = Workspace.objects.create(name="Second", slug="second", owner=self.user)
        WorkspaceMember.objects.create(workspace=second, member=self.user, role=20)
        project = Project.objects.create(
            workspace=second, name="Second", identifier="SEC", network=0
        )
        ProjectMember.objects.create(project=project, member=self.user, role=20)
        endpoint = f"/api/workspaces/second/projects/{project.pk}/ai-assistant/"
        self.assertIsNone(self.client.get(endpoint).data["configuration"])
        self.assertEqual(
            self.client.post(endpoint, self.prompt, format="json").status_code, 400
        )
        self.send.assert_not_called()
        self.save(self.personal)
        self.assertEqual(
            self.client.get(endpoint).data["configuration"]["source"], "personal"
        )

    def test_throttling_is_per_user_and_only_counts_generation(self):
        self.save(self.shared)
        with patch("plane.app.views.external.base.AssistantThrottle.rate", "1/min"):
            self.assertEqual(self.client.get(self.assistant).status_code, 200)
            self.assertEqual(self.ask().status_code, 200)
            self.assertEqual(self.ask().status_code, 429)
            self.client.force_authenticate(self.other)
            self.assertEqual(self.ask().status_code, 200)
        self.assertEqual(self.send.call_count, 2)

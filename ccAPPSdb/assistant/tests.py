import json
import os
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.http import HttpResponse
from django.test import SimpleTestCase, RequestFactory, override_settings
from django.core.exceptions import PermissionDenied

from . import configuration, glm_client, views


class ConfigurationTests(SimpleTestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / "assistant.json"
        self.override = override_settings(CCAPPS_ASSISTANT_CONFIG_FILE=str(self.path))
        self.override.enable()
        self.addCleanup(self.override.disable)

    def request(self, data=None, admin=True):
        factory = RequestFactory()
        request = (
            factory.post("/assistant/configuration/", data)
            if data
            else factory.get("/assistant/configuration/")
        )
        request.user = SimpleNamespace(is_authenticated=True, is_superuser=admin)
        request._dont_enforce_csrf_checks = True
        return request

    def test_file_permissions_and_override(self):
        configuration.save_config(
            dict(base_url="https://example.com", model="test", api_key="secret")
        )
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(glm_client._config()["api_key"], "secret")

    def test_admin_only(self):
        with self.assertRaises(PermissionDenied):
            views.configuration(self.request(admin=False))

    def test_save_preserves_secret_and_does_not_return_it(self):
        configuration.save_config(
            dict(base_url="https://example.com", model="old", api_key="secret")
        )
        with patch("django.shortcuts.render", return_value=HttpResponse()) as render:
            views.configuration(
                self.request(
                    dict(
                        base_url="https://example.com",
                        model="new",
                        api_key="",
                        action="save",
                    )
                )
            )
        self.assertEqual(configuration.read_config()["api_key"], "secret")
        self.assertEqual(configuration.read_config()["model"], "new")
        self.assertNotIn("secret", str(render.call_args.args[2]))

    def test_test_connection_does_not_save(self):
        with (
            patch.object(
                glm_client,
                "stream_message",
                return_value=iter([("content_block_delta", {"delta": {"text": "ok"}})]),
            ),
            patch("django.shortcuts.render", return_value=HttpResponse()) as render,
        ):
            views.configuration(
                self.request(
                    dict(
                        base_url="https://example.com",
                        model="new",
                        api_key="new-secret",
                        action="test",
                    )
                )
            )
        self.assertFalse(self.path.exists())
        context = render.call_args.args[2]
        self.assertIn("成功", context["notice"])
        self.assertEqual(context["form"].data["api_key"], "")

    def test_failure_does_not_expose_provider_secret(self):
        with (
            patch.object(
                glm_client, "stream_message", side_effect=RuntimeError("new-secret")
            ),
            patch("django.shortcuts.render", return_value=HttpResponse()) as render,
        ):
            views.configuration(
                self.request(
                    dict(
                        base_url="https://example.com",
                        model="new",
                        api_key="new-secret",
                        action="test",
                    )
                )
            )
        self.assertNotIn("new-secret", str(render.call_args.args[2]))
        self.assertFalse(self.path.exists())

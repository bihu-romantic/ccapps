"""Instance-wide assistant configuration, kept outside the source tree."""

import json
import os
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from django.conf import settings
from django import forms


class AssistantConfigurationForm(forms.Form):
    base_url = forms.URLField(label="接口地址", max_length=500)
    model = forms.CharField(label="模型名称", max_length=150)
    api_key = forms.CharField(
        label="API 密钥",
        required=False,
        max_length=2000,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="留空保留现有密钥，保存后不回显。",
    )

    def clean_base_url(self):
        value = self.cleaned_data["base_url"].rstrip("/")
        parsed = urlsplit(value)
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise forms.ValidationError("接口地址不能包含账号、密码、查询参数或片段。")
        return value


def config_path():
    return Path(
        getattr(settings, "CCAPPS_ASSISTANT_CONFIG_FILE", None)
        or os.environ.get("CCAPPS_ASSISTANT_CONFIG_FILE")
        or Path.home() / ".config" / "ccapps" / "assistant.json"
    )


def read_config():
    try:
        with config_path().open(encoding="utf-8") as stream:
            data = json.load(stream)
        if not isinstance(data, dict):
            raise ValueError("Invalid assistant configuration")
        return {
            key: data[key] for key in ("base_url", "model", "api_key") if key in data
        }
    except FileNotFoundError:
        return {}


def save_config(config):
    path = config_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=".assistant-")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(config, stream, ensure_ascii=False)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

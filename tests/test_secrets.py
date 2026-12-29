"""The test runs on synthetic values; nothing here is a real secret."""

import pytest
from django.core.exceptions import ImproperlyConfigured

from config.settings import secret


def test_secret_is_read_from_file(tmp_path, monkeypatch):
    path = tmp_path / "value"
    path.write_text("not-a-real-secret\n")
    monkeypatch.setenv("EXAMPLE_FILE", str(path))
    assert secret("EXAMPLE") == "not-a-real-secret"


def test_missing_secret_fails_loudly(monkeypatch):
    monkeypatch.delenv("EXAMPLE_FILE", raising=False)
    with pytest.raises(ImproperlyConfigured):
        secret("EXAMPLE")

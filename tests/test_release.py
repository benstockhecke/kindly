"""
Release stack (ADR-0072): settings that only matter behind the relay.
"""

import pytest
from allauth.account.adapter import get_adapter


def test_rate_limits_count_the_visitor_not_caddy(rf):
    """Caddy sets X-Forwarded-For itself; without trusting it, every visitor
    counted as Caddy's address and a few failed sign-ins locked out all."""
    request = rf.get("/", REMOTE_ADDR="172.18.0.5", HTTP_X_FORWARDED_FOR="203.0.113.9")
    assert get_adapter().get_client_ip(request) == "203.0.113.9"


@pytest.mark.django_db
def test_the_running_version_is_public_and_nothing_else(client, settings):
    """Claude checks on the workstation whether production took over a release
    (ADR-0077): only the number, without signing in."""
    settings.KINDLY_VERSION = "v9.9.9"
    response = client.get("/version/")
    assert response.status_code == 200 and response.json() == {"version": "v9.9.9"}
    assert "no-cache" in response["Cache-Control"]


def test_the_log_never_holds_an_address_that_is_a_key():
    """Links to set a password, invitations and guest links are keys: neither the access log nor kindly's own."""
    import logging

    from config.logformat import JsonFormatter, mask

    for path in (
        "/accounts/password/reset/key/1-abcdef-0123456789/",
        "/invite/SyntheticToken/",
        "/s/SyntheticToken/",
        "/fuer/warteliste/SyntheticToken/austragen/",
    ):
        assert "Synthetic" not in mask(path) and "abcdef" not in mask(path) and "***" in mask(path), path
        record = logging.LogRecord("django.request", logging.WARNING, "", 0, "Not Found: %s", (path,), None)
        assert "***" in JsonFormatter().format(record)
    assert mask("/values/") == "/values/" and mask("/sources/garmin/") == "/sources/garmin/"


def test_gunicorn_uses_the_masked_log():
    import runpy
    from pathlib import Path

    from django.conf import settings

    found = runpy.run_path(str(Path(settings.BASE_DIR) / "gunicorn.conf.py"))["logger_class"]
    response = type("R", (), {"status": "200 OK", "sent": 1, "headers": []})()
    environ = {
        "REQUEST_METHOD": "GET",
        "RAW_URI": "/invite/abc123/",
        "SERVER_PROTOCOL": "HTTP/1.1",
        "PATH_INFO": "/invite/abc123/",
    }
    from datetime import timedelta

    from gunicorn.config import Config

    atoms = found(Config()).atoms(response, type("Q", (), {"headers": []})(), environ, timedelta(0))
    assert atoms["U"] == "/invite/***/" and "abc123" not in atoms["r"]

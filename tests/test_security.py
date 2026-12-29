import pytest
from django.core.checks import run_checks
from django.urls import reverse

pytestmark = pytest.mark.django_db


def test_security_headers_on_login_page(client):
    response = client.get(reverse("account_login"))
    csp = response.headers["Content-Security-Policy"]
    assert "script-src 'self'" in csp
    assert "unsafe-inline" not in csp
    assert "unsafe-eval" not in csp
    assert "frame-ancestors 'none'" in csp
    # a photo chosen for the assistant is shown and made smaller in the page first (ADR-0192, request, 2026-12-17
    assert "img-src 'self' data: blob:" in csp
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "same-origin"


def test_cookies_are_hardened(client, make_user):
    from conftest import login

    make_user()
    response = login(client, "alice@example.com")
    cookie = response.cookies["__Host-sessionid"]
    assert cookie["secure"]
    assert cookie["httponly"]
    assert cookie["samesite"] == "Lax"


def test_deployment_checks_pass(settings):
    settings.SECURE_SSL_REDIRECT = True  # the production value (see conftest)
    # HSTS (W004) is intentionally off on the development system: its CA is
    # local and the name may still change. It is switched on in production.
    # mail.E001: the test runner itself swaps in the in-memory mail backend.
    allowed = {"security.W004", "mail.E001"}
    problems = [m for m in run_checks(include_deployment_checks=True) if m.id not in allowed]
    assert problems == []


def test_argon2_is_used_for_new_passwords(make_user):
    assert make_user().password.startswith("argon2")


def test_static_addresses_carry_the_release_and_pages_are_fetched_ahead_safely(settings, make_user):
    from django.templatetags.static import static

    from test_sharing import signed_in

    assert "?v=" not in static("css/kindly.css")  # development: plain addresses
    settings.KINDLY_VERSION = "v9.9.9"
    assert static("css/kindly.css").endswith("css/kindly.css?v=v9.9.9")
    settings.KINDLY_VERSION = "dev"
    make_user("alice@example.com")
    response = signed_in("alice@example.com").get(reverse("home"))
    page = response.content.decode()
    assert '<script type="speculationrules">' in page and '"/accounts/*"' in page and "prefetch" in page
    assert "prerender" not in page  # fetched ahead, never run ahead
    import json

    rules = json.loads(page.split('<script type="speculationrules">')[1].split("</script>")[0])
    assert rules["prefetch"][0]["eagerness"] == "moderate"
    assert "'inline-speculation-rules'" in response.headers["Content-Security-Policy"]

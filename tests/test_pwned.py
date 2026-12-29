"""
Password check against Pwned Passwords via the worker (ASVS 6.2.12,
accounts/pwned.py). The Pwned Passwords API is replaced by a synthetic one;
all passwords are invented.
"""

import logging
from datetime import timedelta

import httpx
import pytest
from django.core.exceptions import ValidationError
from django.db import ProgrammingError, connections, transaction
from django.urls import reverse
from django.utils import timezone

from accounts import pwned
from accounts.models import SecurityPolicy
from conftest import PASSWORD, db_role, login
from core.models import PwnedRange

pytestmark = pytest.mark.django_db

BREACHED = "a synthetic breached passphrase"
SAFE = "a synthetic unbreached passphrase"


def fake_api(breached=(BREACHED,), status=200, requests=None):
    def handle(request: httpx.Request) -> httpx.Response:
        if requests is not None:
            requests.append(request)
        if status != 200:
            return httpx.Response(status)
        prefix = request.url.path.rsplit("/", 1)[-1]
        lines = [f"{pwned.split_hash(p)[1]}:42" for p in breached if pwned.split_hash(p)[0] == prefix]
        lines += ["0" * 35 + ":3", "F" * 35 + ":0"]  # one real-looking entry, one padding line
        return httpx.Response(200, text="\r\n".join(lines))

    return pwned.make_client(httpx.MockTransport(handle))


@pytest.fixture
def worker_answers(monkeypatch, settings):
    """While the web process waits, the 'worker' fetches from the synthetic API."""
    settings.KINDLY_PWNED_WAIT_SECONDS = 2
    client = fake_api()

    def sleep(seconds):
        with db_role("kindly_worker"):
            pwned.serve_requests(client)

    monkeypatch.setattr(pwned.time, "sleep", sleep)


def validate(password):
    pwned.PwnedPasswordValidator().validate(password)


def test_breached_password_is_refused(worker_answers):
    with pytest.raises(ValidationError) as error:
        validate(BREACHED)
    assert error.value.code == "password_breached"


def test_other_password_is_accepted(worker_answers):
    validate(SAFE)


def test_only_the_prefix_is_stored_and_sent(monkeypatch, settings):
    settings.KINDLY_PWNED_WAIT_SECONDS = 2
    requests = []
    client = fake_api(requests=requests)

    def sleep(seconds):  # the worker role serves while the web role waits
        with db_role("kindly_worker"):
            pwned.serve_requests(client)

    monkeypatch.setattr(pwned.time, "sleep", sleep)
    prefix, suffix = pwned.split_hash(BREACHED)
    with pytest.raises(ValidationError):
        validate(BREACHED)
    [request] = requests
    assert request.url == pwned.API + prefix
    assert request.headers["Add-Padding"] == "true"
    assert suffix not in str(request.url) and BREACHED not in str(request.url)
    row = PwnedRange.objects.get()
    assert row.prefix == prefix and row.fetched_at and row.requested_at is None


def test_padding_lines_are_ignored():
    assert pwned.parse("A" * 35 + ":2\r\n" + "B" * 35 + ":0\r\nbroken\r\n") == ["A" * 35]


def test_without_worker_the_password_is_accepted_and_logged(caplog):
    with caplog.at_level(logging.WARNING):
        validate(BREACHED)
    assert "unavailable" in caplog.text
    prefix, suffix = pwned.split_hash(BREACHED)
    assert suffix not in caplog.text and prefix not in caplog.text
    assert PwnedRange.objects.get().requested_at  # waiting for the worker


def test_fresh_range_is_used_without_asking_again(worker_answers):
    validate(SAFE)
    with db_role("kindly_worker"):
        PwnedRange.objects.update(fetched_at=timezone.now())
    requested = PwnedRange.objects.filter(requested_at__isnull=False).count()
    validate(SAFE)
    assert PwnedRange.objects.filter(requested_at__isnull=False).count() == requested


def test_check_can_be_switched_off(worker_answers):
    SecurityPolicy(check_breached_passwords=False).save()
    validate(BREACHED)
    assert not PwnedRange.objects.exists()


def test_unreachable_service_is_marked_and_not_retried_at_once():
    prefix, _ = pwned.split_hash(BREACHED)
    PwnedRange.objects.create(prefix=prefix, requested_at=timezone.now())
    requests = []
    client = fake_api(status=503, requests=requests)
    with db_role("kindly_worker"):
        assert pwned.serve_requests(client) == 0
        assert pwned.serve_requests(client) == 0
    assert len(requests) == 1
    assert PwnedRange.objects.get().failed_at is not None


def test_old_ranges_are_removed_and_invalid_prefixes_dropped():
    PwnedRange.objects.create(prefix="ABCDE", suffixes="X", fetched_at=timezone.now() - timedelta(days=8))
    PwnedRange.objects.create(prefix="zz'--", requested_at=timezone.now())
    with db_role("kindly_worker"):
        pwned.serve_requests(fake_api())
    assert not PwnedRange.objects.exists()


def test_web_role_cannot_write_ranges():
    PwnedRange.objects.create(prefix="ABCDE", requested_at=timezone.now())
    with pytest.raises(ProgrammingError, match="permission denied"):
        with transaction.atomic(using="data"), connections["data"].cursor() as cursor:
            cursor.execute("UPDATE pwned_range SET suffixes = 'X'")


def test_password_change_refuses_breached_password(client, make_user, worker_answers):
    make_user()
    login(client, "alice@example.com")
    response = client.post(
        reverse("account_change_password"), {"oldpassword": PASSWORD, "password1": BREACHED, "password2": BREACHED}
    )
    assert response.status_code == 200
    assert "Datenleck" in response.content.decode() or "data breach" in response.content.decode()

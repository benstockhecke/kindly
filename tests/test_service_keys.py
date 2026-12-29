"""
Keys of the services kindly uses, entered in the administration (ADR-0175, request, 2026-12-13: "API Keys will ich in der
Verwaltung eingeben und konfigurieren können"). All keys synthetic.
"""

import pytest
from django.db import ProgrammingError, router, transaction
from django.test import override_settings
from django.urls import reverse

from conftest import db_role
from sources import keys, registry
from sources.models import ServiceKey
from test_administration_additions import role_name
from test_roles import signed_in_admin

pytestmark = pytest.mark.django_db
KAGI = "kagi-synthetic-0000000000000000000000abcd"


@pytest.fixture
def operation(make_user, totp_for):
    return signed_in_admin(make_user, totp_for, "ops@example.com", roles=[role_name("operation")])


def _save(client, name, text="", remove=False):
    body = {"name": name, "text": text, **({"remove": "1"} if remove else {})}
    return client.post(reverse("administration:service_keys"), body)


def test_a_secret_entered_is_only_for_the_worker(operation):
    page = operation.get(reverse("administration:service_keys")).content.decode()
    assert "Kagi" in page and "Microsoft" in page and "Polar" in page
    assert _save(operation, "kagi_api_key", KAGI).status_code == 302
    page = operation.get(reverse("administration:service_keys")).content.decode()
    assert KAGI not in page and "abcd" in page  # only its last characters
    stored = ServiceKey.objects.filter(name="kagi_api_key").values("hint", "value", "key_id").get()
    assert stored["hint"] == "abcd" and stored["value"] == "" and stored["key_id"]
    with pytest.raises(ProgrammingError), transaction.atomic(using=router.db_for_read(ServiceKey)):  # never read back
        list(ServiceKey.objects.values("ciphertext"))
    assert keys.secret("kagi_api_key") != KAGI  # nor through the module
    with db_role("kindly_worker"):
        keys.forget()
        assert keys.secret("kagi_api_key") == KAGI
    from django.contrib.admin.models import LogEntry

    assert LogEntry.objects.filter(change_message="service key kagi_api_key set").exists()
    assert not LogEntry.objects.filter(change_message__contains=KAGI).exists()


def test_removed_here_the_file_counts_again(operation, settings):
    settings.KINDLY_KAGI_API_KEY = "from-the-file"
    _save(operation, "kagi_api_key", KAGI)
    _save(operation, "kagi_api_key", remove=True)
    assert not ServiceKey.objects.exists()
    with db_role("kindly_worker"):
        keys.forget()
        assert keys.secret("kagi_api_key") == "from-the-file"


@override_settings(KINDLY_MICROSOFT_CLIENT_ID="")
def test_a_client_id_entered_offers_its_source(operation):
    """Without a client id the Outlook calendar through Graph is not offered; entered in the administration it is,
    without a restart and without the server's file."""
    with pytest.raises(registry.UnknownSource):
        registry.get("outlook_write")
    assert "outlook_write" not in {a.source for a in registry.all_adapters()}
    _save(operation, "microsoft_client_id", "00000000-synthetic-client")
    keys.forget()
    assert registry.get("outlook_write").client_id() == "00000000-synthetic-client"
    page = operation.get(reverse("administration:service_keys")).content.decode()
    assert "00000000-synthetic-client" in page  # no secret: shown as it is
    _save(operation, "microsoft_client_id", remove=True)
    keys.forget()
    with pytest.raises(registry.UnknownSource):
        registry.get("outlook_write")


def test_only_who_may_change_keys_changes_them(make_user, totp_for):
    looking = signed_in_admin(make_user, totp_for, "audit@example.com", roles=[role_name("audit")])
    assert looking.get(reverse("administration:service_keys")).status_code in (200, 403)
    assert _save(looking, "kagi_api_key", KAGI).status_code == 403
    assert not ServiceKey.objects.exists()


def test_unknown_names_are_refused(operation):
    assert _save(operation, "anything", "x").status_code == 404

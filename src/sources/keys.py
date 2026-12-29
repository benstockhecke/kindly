"""
Keys and settings of the services kindly itself uses (ADR-0175), entered in the administration ("Access to
services"). Each one has a place in the environment or the secrets files as before (ADR-0072); a value entered in the
administration counts first, an empty one there means: the file counts again.

* ``value(name)``: a setting that is no secret (a client id, the tenant), for every process.
* ``secret(name)``: a secret, only in the worker: the web process cannot read it (no SELECT on ``ciphertext``).
* ``store`` / ``clear``: the administration's part; a secret is encrypted with the worker's public key.

Reads are kept for half a minute per process, so the pages do not ask the database for every adapter.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from django.conf import settings
from django.utils.translation import gettext_lazy as _

TTL = 30.0  # seconds a process keeps what it read


@dataclass(frozen=True)
class Key:
    name: str
    service: object  # its name, shown
    label: object
    setting: str  # the setting of the environment or secrets file that counts without a value here
    secret: bool
    help: object = ""


KEYS = (
    Key(
        "kagi_api_key",
        "Kagi",
        _("API key"),
        "KINDLY_KAGI_API_KEY",
        True,
        _("kagi.com, Settings, API. Looks up medications by name, photo and barcode (without AI)."),
    ),
    Key("polar_client_id", "Polar", _("Client ID"), "KINDLY_POLAR_CLIENT_ID", False, _("admin.polaraccesslink.com")),
    Key("polar_client_secret", "Polar", _("Client secret"), "KINDLY_POLAR_CLIENT_SECRET", True),
    Key(
        "google_client_id",
        "Google",
        _("Client ID"),
        "KINDLY_GOOGLE_CLIENT_ID",
        False,
        _("console.cloud.google.com: writing into Google calendars"),
    ),
    Key("google_client_secret", "Google", _("Client secret"), "KINDLY_GOOGLE_CLIENT_SECRET", True),
    Key(
        "microsoft_client_id",
        "Microsoft",
        _("Application (client) ID"),
        "KINDLY_MICROSOFT_CLIENT_ID",
        False,
        _("entra.microsoft.com, app registrations: Outlook calendars"),
    ),
    Key(
        "microsoft_tenant",
        "Microsoft",
        _("Tenant"),
        "KINDLY_MICROSOFT_TENANT",
        False,
        _("“common” for work and personal accounts, “consumers” for personal ones only"),
    ),
    Key("microsoft_client_secret", "Microsoft", _("Client secret (value)"), "KINDLY_MICROSOFT_CLIENT_SECRET", True),
    Key("yazio_client_id", "YAZIO", _("Client ID"), "KINDLY_YAZIO_CLIENT_ID", False, _("docs/quellen/yazio.md")),
    Key("yazio_client_secret", "YAZIO", _("Client secret"), "KINDLY_YAZIO_CLIENT_SECRET", True),
)
BY_NAME = {k.name: k for k in KEYS}

_cache: dict[str, tuple[float, object]] = {}


def forget() -> None:
    """After a change: this process reads anew at once (the others within TTL)."""
    _cache.clear()


def _cached(name: str, load):
    now = time.monotonic()
    found = _cache.get(name)
    if found and now - found[0] < TTL:
        return found[1]
    loaded = load()
    _cache[name] = (now, loaded)
    return loaded


def _row(name: str, *fields):
    from django.db import DatabaseError, router, transaction

    from .models import ServiceKey

    try:
        with transaction.atomic(using=router.db_for_read(ServiceKey)):  # a refused read leaves the rest intact
            return ServiceKey.objects.filter(name=name).values(*fields).first()
    except (DatabaseError, RuntimeError):  # before the migration, a role that may not read it (the web process:
        return None  # ciphertext), or no database at all (a test of an adapter alone): the file counts


def _setting(key: Key) -> str:
    """The environment or secrets file, read each time (tests change settings)."""
    return str(getattr(settings, key.setting, "") or "").strip()


def value(name: str) -> str:
    """A setting that is no secret: from the administration, else from the environment."""
    key = BY_NAME[name]
    row = _cached(name, lambda: _row(name, "value"))
    return (row or {}).get("value") or _setting(key)


def secret(name: str) -> str:
    """A secret, in the worker only: from the administration, else from the secrets file."""
    from . import crypto

    key = BY_NAME[name]
    row = _cached(f"secret:{name}", lambda: _row(name, "key_id", "ciphertext"))
    if row and row["ciphertext"]:
        try:
            return crypto.decrypt(
                bytes(row["ciphertext"]), kid=row["key_id"], subject_id=_binding(name), connection_id=0
            )["secret"]
        except Exception:  # noqa: BLE001 - not the worker, or a key that is gone: the file counts
            pass
    return _setting(key)


def _binding(name: str) -> str:
    """Bound to its name: a ciphertext copied to another key does not decrypt (sources/crypto.py)."""
    return f"service:{name}"


def shown() -> list[dict]:
    """For the administration: each key, whether it is set here or by the file, a secret only by its last characters."""
    from .models import ServiceKey

    rows = {r["name"]: r for r in ServiceKey.objects.values("name", "value", "hint", "key_id", "updated_at")}
    found = []
    for key in KEYS:
        row = rows.get(key.name) or {}
        here = bool(row.get("key_id")) if key.secret else bool(row.get("value"))
        from_file = bool(_setting(key)) if not key.secret else None  # the web process never sees a secrets file
        found.append(
            {
                "key": key,
                "here": here,
                "value": row.get("value", "") if not key.secret else "",
                "hint": row.get("hint", "") if key.secret else "",
                "file": from_file,
                "updated": row.get("updated_at"),
            }
        )
    return found


def store(name: str, text: str) -> None:
    """Set a key in the administration; an empty text removes it (then the file counts again)."""
    from . import crypto
    from .models import ServiceKey

    key = BY_NAME[name]
    text = text.strip()
    row = ServiceKey.objects.filter(name=name).only("id", "name").first()
    if not text:
        if row is not None:
            row.delete()
        forget()
        return
    row = row or ServiceKey(name=name)
    if key.secret:
        row.key_id, row.ciphertext = crypto.encrypt({"secret": text}, subject_id=_binding(name), connection_id=0)
        row.hint, row.value = text[-4:], ""
        fields = ["key_id", "ciphertext", "hint", "value", "updated_at"]
    else:
        row.value = text[:300]
        fields = ["value", "updated_at"]
    if row.pk is None:
        row.save()
    else:
        row.save(update_fields=fields)
    forget()

"""
Check new passwords against Pwned Passwords (ASVS 6.2.12, docs/asvs-l2.md).

Pwned Passwords (haveibeenpwned.com, data under CC BY 4.0) knows the SHA-1
hashes of about a billion passwords from data breaches. Its range API works
with k-anonymity: you send only the first 5 hex characters of a hash and get
back all suffixes that start with them (several hundred), then compare
locally. Nobody learns the password or even its full hash.

kindly's web process has no internet access on purpose (ADR-0006), so the
worker fetches the ranges:

1. Web (password validator): SHA-1 of the new password. If the range for its
   first 5 characters is stored and less than a day old, compare. Otherwise
   write a request row (only the prefix) and wait up to
   ``KINDLY_PWNED_WAIT_SECONDS`` for the worker.
2. Worker (own thread, every half second): fetch requested ranges with
   ``Add-Padding`` (the answer size reveals nothing either), store them.
3. If Pwned Passwords cannot be reached in time, the password is accepted
   (Django's list of common passwords still applies) and the outage is
   logged, without any hash.

Ranges are kept for a day, then fetched again on demand; old ones are
deleted.
"""

from __future__ import annotations

import hashlib
import logging
import time
from datetime import timedelta

import httpx
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import DatabaseError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from core import net
from core.models import PwnedRange
from core.routers import DATABASE

from . import policy

logger = logging.getLogger("kindly.pwned")

API = "https://api.pwnedpasswords.com/range/"
FRESH = timedelta(days=1)
KEEP = timedelta(days=7)
POLL = 0.2


def split_hash(password: str) -> tuple[str, str]:
    digest = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()  # noqa: S324 (the API's format)
    return digest[:5], digest[5:]


# --- Web process ----------------------------------------------------------------------


def _fresh(prefix: str) -> PwnedRange | None:
    return PwnedRange.objects.filter(prefix=prefix, fetched_at__gte=timezone.now() - FRESH).first()


def lookup(prefix: str, wait: float) -> set[str] | None:
    """The suffixes of the range, or None if it is not available in time."""
    found = _fresh(prefix)
    if found is None:
        with transaction.atomic(using=DATABASE):
            row, _created = PwnedRange.objects.select_for_update().get_or_create(prefix=prefix)
            if row.requested_at is None:
                row.requested_at = timezone.now()
                row.save(update_fields=["requested_at"])
        deadline = time.monotonic() + wait
        while found is None and time.monotonic() < deadline:
            time.sleep(POLL)
            found = _fresh(prefix)
    if found is None:
        return None
    return set(found.suffixes.split())


class PwnedPasswordValidator:
    def validate(self, password, user=None):
        if not policy.current().check_breached_passwords:
            return
        prefix, suffix = split_hash(password)
        try:
            suffixes = lookup(prefix, settings.KINDLY_PWNED_WAIT_SECONDS)
        except DatabaseError:
            suffixes = None
        if suffixes is None:
            logger.warning("breached-password check unavailable, password accepted without it")
            return
        if suffix in suffixes:
            raise ValidationError(
                _("This password has appeared in a data breach and is known to attackers. Please choose another one."),
                code="password_breached",
            )

    def get_help_text(self):
        return _(
            "Your password is checked against known data breaches (Pwned Passwords by haveibeenpwned.com, CC BY 4.0)."
        )


# --- Worker -------------------------------------------------------------------------------


def make_client(transport: httpx.BaseTransport | None = None) -> httpx.Client:
    return net.client(
        timeout=httpx.Timeout(5.0),
        transport=transport,
        headers={"User-Agent": "kindly-password-check", "Add-Padding": "true"},
    )


def parse(text: str) -> list[str]:
    suffixes = []
    for line in text.splitlines():
        suffix, _, count = line.strip().partition(":")
        if len(suffix) == 35 and count.strip().isdigit() and int(count) > 0:  # padding lines have count 0
            suffixes.append(suffix.upper())
    return suffixes


def serve_requests(client: httpx.Client) -> int:
    """Fetch all requested ranges. Returns how many were fetched."""
    now = timezone.now()
    PwnedRange.objects.filter(fetched_at__lt=now - KEEP).delete()
    PwnedRange.objects.filter(fetched_at__isnull=True, requested_at__lt=now - KEEP).delete()
    waiting = list(
        PwnedRange.objects.filter(requested_at__isnull=False)
        .exclude(fetched_at__gte=now - FRESH)
        .exclude(failed_at__gte=now - timedelta(seconds=30))  # do not hammer an unreachable service
        .values_list("prefix", flat=True)[:20]
    )
    done = 0
    for prefix in waiting:
        if len(prefix) != 5 or any(c not in "0123456789ABCDEF" for c in prefix):
            PwnedRange.objects.filter(prefix=prefix).delete()
            continue
        try:
            response = client.get(API + prefix)
            response.raise_for_status()
            suffixes = parse(response.text)
            if not suffixes:
                raise ValueError("empty range")
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("pwned range fetch failed: %s", type(exc).__name__)
            PwnedRange.objects.filter(prefix=prefix).update(failed_at=timezone.now())
            continue
        PwnedRange.objects.filter(prefix=prefix).update(
            suffixes="\n".join(suffixes),
            fetched_at=timezone.now(),
            requested_at=None,
            failed_at=None,
        )
        done += 1
    return done


def serve_forever(stop, client: httpx.Client | None = None) -> None:
    """Worker thread: answer requests quickly while the import loop does its work."""
    from django.db import close_old_connections

    client = client or make_client()
    while not stop.is_set():
        try:
            serve_requests(client)
        except DatabaseError as exc:
            logger.warning("pwned service pass failed: %s", type(exc).__name__)
        close_old_connections()
        stop.wait(0.5)

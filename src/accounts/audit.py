"""
Writing the security log (ADR-0013, ``SecurityEvent``).

``record()`` is called by the signal receivers below (sign-in, password,
email, MFA), by the session middleware (re-authentication, automatic
sign-out), by the account pages (export, deletion) and by the administration.

* **IP addresses are shortened** before they are stored: IPv4 to /24
  (``192.0.2.0``), IPv6 to /48. Enough to tell "my home network" from
  "somewhere else", not enough to pin down a device. The client address comes
  from Caddy (``X-Forwarded-For``); only Caddy can reach the web process.
* **Failed sign-ins for addresses without an account** are recorded without
  the address: it is personal data of someone who is not a user.
* A failure to write the log never breaks the action itself; it is reported
  in the application log instead (without details).
"""

from __future__ import annotations

import ipaddress
import logging

from allauth.account.signals import (
    email_added,
    email_changed,
    email_confirmed,
    email_removed,
    password_changed,
    password_reset,
    password_set,
)
from allauth.mfa.signals import authentication_failed, authenticator_added, authenticator_removed, authenticator_reset
from django.contrib.auth import get_user_model
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.db import DatabaseError
from django.dispatch import receiver

logger = logging.getLogger("kindly.audit")

EXPIRED_FLAG = "_kindly_session_expired"


def client_ip(request) -> str:
    if request is None:
        return ""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    raw = forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR", "")
    try:
        address = ipaddress.ip_address(raw)
    except ValueError:
        return ""
    prefix = 24 if address.version == 4 else 48
    return str(ipaddress.ip_network(f"{address}/{prefix}", strict=False).network_address)


def record(request, kind: str, user=None, *, actor=None, detail: str = "") -> None:
    from .models import SecurityEvent

    if user is None and request is not None and getattr(request, "user", None) is not None:
        if request.user.is_authenticated:
            user = request.user
    try:
        SecurityEvent.objects.create(
            kind=kind,
            user=user,
            actor=actor if actor is not None and actor != user else None,
            ip=client_ip(request),
            user_agent=(request.META.get("HTTP_USER_AGENT", "") if request is not None else "")[:200],
            detail=detail[:200],
        )
    except DatabaseError as exc:
        logger.error("security log not written: %s", type(exc).__name__)


# --- Signals -----------------------------------------------------------------------------

K = None  # set lazily, models are not ready at import time


def _kinds():
    global K
    if K is None:
        from .models import SecurityEvent

        K = SecurityEvent.Kind
    return K


@receiver(user_logged_in)
def _logged_in(sender, request, user, **kwargs):
    record(request, _kinds().LOGIN, user)


@receiver(user_logged_out)
def _logged_out(sender, request, user, **kwargs):
    if user is None:
        return
    kind = _kinds().SESSION_EXPIRED if getattr(request, EXPIRED_FLAG, False) else _kinds().LOGOUT
    record(request, kind, user)


@receiver(user_login_failed)
def _login_failed(sender, credentials, request=None, **kwargs):
    identifier = credentials.get("email") or credentials.get("username") or ""
    user = get_user_model().objects.filter(email__iexact=identifier).first() if identifier else None
    record(request, _kinds().LOGIN_FAILED, user, detail="" if user else "unknown account")


@receiver(authentication_failed)
def _mfa_failed(sender, request, user, **kwargs):
    record(request, _kinds().MFA_FAILED, user)


def _simple(kind_name):
    def receiver_(sender, request=None, user=None, **kwargs):
        if user is None and "email_address" in kwargs:
            user = kwargs["email_address"].user
        record(request, getattr(_kinds(), kind_name), user)

    return receiver_


for _signal, _kind in [
    (password_set, "PASSWORD_SET"),
    (password_changed, "PASSWORD_CHANGED"),
    (password_reset, "PASSWORD_RESET"),
    (email_added, "EMAIL_ADDED"),
    (email_removed, "EMAIL_REMOVED"),
    (email_changed, "EMAIL_CHANGED"),
    (email_confirmed, "EMAIL_CONFIRMED"),
    (authenticator_added, "MFA_ADDED"),
    (authenticator_removed, "MFA_REMOVED"),
    (authenticator_reset, "MFA_RESET"),
]:
    _signal.connect(_simple(_kind), weak=False, dispatch_uid=f"kindly-audit-{_kind}")

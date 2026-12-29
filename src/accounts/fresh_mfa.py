"""
Changing the email address of an account with a second factor (ADR-0078).

allauth refuses to add an address to such an account at all: an unconfirmed
address next to a second factor could otherwise be a way in. kindly allows
it, but only right after the second factor was asked again: the email page
first leads to allauth's "confirm with your second factor" page whenever the
last time the factor was used is longer ago than the re-authentication
window (ACCOUNT_REAUTHENTICATION_TIMEOUT, 5 minutes). The new address still
has to be confirmed by mail before it replaces the old one
(ACCOUNT_CHANGE_EMAIL). Accounts without a second factor keep allauth's
re-authentication with the password.
"""

from __future__ import annotations

import time
from functools import wraps
from urllib.parse import urlencode

from allauth.account.internal.flows.login import get_authentication_records
from allauth.mfa.utils import is_mfa_enabled
from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse

from .middleware import SECOND_FACTOR_TYPES


def recently_confirmed_with_mfa(request) -> bool:
    records = [r for r in get_authentication_records(request, request.user) if r.get("method") == "mfa"]
    return bool(records) and time.time() - records[-1]["at"] < settings.ACCOUNT_REAUTHENTICATION_TIMEOUT


def fresh_mfa_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        user = request.user
        if (
            user.is_authenticated
            and is_mfa_enabled(user, types=SECOND_FACTOR_TYPES)
            and not recently_confirmed_with_mfa(request)
        ):
            return redirect(f"{reverse('mfa_reauthenticate')}?{urlencode({'next': request.get_full_path()})}")
        return view(request, *args, **kwargs)

    return wrapper

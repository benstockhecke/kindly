"""
Session lifetime and session ids (ASVS 5.0 V7, docs/asvs-l2.md).

Django keeps a session until its cookie expires and extends that whenever the
session changes; it has no inactivity timeout and no lifetime counted from
the login. This middleware adds both:

* **Inactivity:** signed out after a time without a request (30 minutes).
* **Absolute lifetime:** signed out a fixed time after signing in (12
  hours), however active the session is.

Both values are security settings in the admin (``SecurityPolicy``).

**A trusted device** (ADR-0184; 2026-12-14, the app on a phone): right after signing in with a second factor,
a person may mark the device they use as trusted. That session then lasts ``trusted_device_days`` from that moment,
without the two limits above; its cookie lasts as long. Sensitive actions still ask again (re-authentication), the
person ends the trust on the page "This device" or by ending the session, and a new password ends every trusted
session. Not for administration and professional accounts, and only while the person has a second factor.

It also gives the session a new id after a *re-authentication* (password or
second factor asked again before a sensitive action). Django does that on
login only (ASVS 7.2.4).
"""

import time

from allauth.account.internal.flows.login import AUTHENTICATION_METHODS_SESSION_KEY
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.signals import user_logged_in
from django.contrib.auth.views import redirect_to_login
from django.dispatch import receiver
from django.utils.translation import gettext as _

from . import audit, policy

SIGNED_IN_AT = "kindly_signed_in_at"
SEEN_AT = "kindly_seen_at"
# Writing the time on every request would save the session every time;
# a minute of imprecision is fine.
SEEN_RESOLUTION = 60
TRUSTED_UNTIL = "kindly_trusted_until"  # a trusted device (ADR-0184): the session ends at this time
OFFER = "kindly_offer_trust"  # just signed in: the first page asks whether to trust this device (request, 2026-12-14
NOT_ASKED = "kindly_trust_no"  # a cookie: "do not ask again on this device"
FRESH = 300  # seconds after a sign-in with the second factor in which trusting needs no further confirmation


def may_trust(user) -> bool:
    """Whether this account may mark a device as trusted: switched on by the operator, a person of their own (no
    administration, no professional or accompanying account), with a real second factor."""
    from allauth.mfa.models import Authenticator
    from allauth.mfa.utils import is_mfa_enabled

    if policy.current().trusted_device_days <= 0 or not user.is_authenticated:
        return False
    if user.is_staff or user.is_superuser or getattr(user, "is_professional", False) or user.accompanies:
        return False
    return is_mfa_enabled(user, types=[Authenticator.Type.TOTP, Authenticator.Type.WEBAUTHN])


def signed_in_with_second_factor(session) -> bool:
    """The session's sign-in used the second factor (allauth records the methods)."""
    return any(m.get("method") == "mfa" for m in session.get(AUTHENTICATION_METHODS_SESSION_KEY, []))


def signed_in_just_now(session) -> bool:
    """The second factor of this sign-in was given within the last minutes: trusting needs nothing more."""
    found = [m for m in session.get(AUTHENTICATION_METHODS_SESSION_KEY, []) if m.get("method") == "mfa"]
    return bool(found) and time.time() - float(found[-1].get("at") or 0) < FRESH


def trusted_until(request) -> float | None:
    found = getattr(request, "session", {}).get(TRUSTED_UNTIL) if hasattr(request, "session") else None
    return float(found) if isinstance(found, (int, float)) else None


def trust(request) -> bool:
    """Marks this device as trusted, from now for ``trusted_device_days``."""
    if not may_trust(getattr(request, "login_user", None) or request.user):
        return False
    if not signed_in_with_second_factor(request.session):
        return False
    until = time.time() + policy.current().trusted_device_days * 86400
    request.session[TRUSTED_UNTIL] = until
    request.session.set_expiry(int(until - time.time()))  # the cookie lasts as long
    request.session.cycle_key()  # a new id for the longer life
    audit.record(request, "device_trusted")
    return True


def untrust(request) -> None:
    """Ends the trust of this device: it is signed out (the normal limits would end it anyway)."""
    audit.record(request, "device_untrusted")
    logout(request)


def end_trusted_sessions(user, keep_key: str = "") -> int:
    """Every trusted session of the account but ``keep_key`` ends: after a new password (ADR-0184)."""
    from importlib import import_module

    from allauth.usersessions.models import UserSession
    from django.conf import settings

    store_class = import_module(settings.SESSION_ENGINE).SessionStore
    ended = 0
    for row in UserSession.objects.filter(user_id=user.pk):
        if row.session_key == keep_key:
            continue
        store = store_class(session_key=row.session_key)
        if store.get(TRUSTED_UNTIL):
            store.delete()
            row.delete()
            ended += 1
    return ended


@receiver(user_logged_in)
def remember_sign_in(sender, request, user, **kwargs):
    if request is not None and hasattr(request, "session"):
        now = time.time()
        request.session[SIGNED_IN_AT] = now
        request.session[SEEN_AT] = now
        if not request.COOKIES.get(NOT_ASKED):
            request.session[OFFER] = True


def _reauthentications(session) -> int:
    return sum(1 for m in session.get(AUTHENTICATION_METHODS_SESSION_KEY, []) if m.get("reauthenticated"))


def _back_to(request) -> str:
    """Where to go after signing in again: for a form that was sent, the page it was on."""
    if request.method == "POST":
        from urllib.parse import urlsplit

        from django.utils.http import url_has_allowed_host_and_scheme

        referer = request.META.get("HTTP_REFERER", "")
        if referer and url_has_allowed_host_and_scheme(
            referer, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        ):
            parts = urlsplit(referer)
            return parts.path + (f"?{parts.query}" if parts.query else "")
        return "/"
    return request.get_full_path()


def time_left(request) -> int | None:
    """Seconds until this session ends without a further request (B01), or None when signed out."""
    session = getattr(request, "session", None)
    if session is None or not request.user.is_authenticated:
        return None
    rules, now = policy.current(), time.time()
    until = trusted_until(request)
    if until is not None:
        return max(0, int(until - now))
    seen, signed_in = session.get(SEEN_AT) or now, session.get(SIGNED_IN_AT) or now
    return max(0, int(min(seen + rules.session_idle_minutes * 60, signed_in + rules.session_max_hours * 3600) - now))


def keep_alive(request):
    """POST from session.js after "Stay signed in": counts as activity (B01, WCAG 2.2.1). The absolute
    lifetime is not extended."""
    from django.http import HttpResponseNotAllowed, JsonResponse

    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    if not request.user.is_authenticated:
        return JsonResponse({"left": 0}, status=401)
    request.session[SEEN_AT] = time.time()
    return JsonResponse({"left": time_left(request)})


def _offer(request):
    """Right after signing in: the first page shown asks whether to trust this device (ADR-0184), once."""
    from django.shortcuts import redirect
    from django.urls import reverse
    from django.utils.http import urlencode

    session = request.session
    if not session.get(OFFER) or request.method != "GET" or request.path.startswith(("/api/", "/static/")):
        return None
    if request.headers.get("Accept", "").startswith("application/json"):
        return None
    page = reverse("this_device")
    if request.path.startswith(("/accounts/", page)):  # signing in is not over yet, or the question itself
        return None
    session.pop(OFFER, None)
    account = getattr(request, "login_user", None) or request.user
    if trusted_until(request) is not None or not may_trust(account) or not signed_in_with_second_factor(session):
        return None
    return redirect(f"{page}?{urlencode({'next': request.get_full_path(), 'asked': 1})}")


class SessionLifetimeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            now = time.time()
            session = request.session
            signed_in = session.get(SIGNED_IN_AT)
            seen = session.get(SEEN_AT)
            if signed_in is None:  # session from before this middleware existed
                signed_in = seen = now
                session[SIGNED_IN_AT] = now
            rules = policy.current()
            idle, lifetime = rules.session_idle_minutes * 60, rules.session_max_hours * 3600
            until = trusted_until(request)
            if until is not None and not may_trust(
                getattr(request, "login_user", None) or user
            ):  # switched off, or no longer a person with a factor
                session.pop(TRUSTED_UNTIL, None)
                until = None
            if until is not None:
                ended = now > until  # a trusted device: only its own end counts (ADR-0184)
            else:
                ended = now - signed_in > lifetime or (seen is not None and now - seen > idle)
            if ended:
                setattr(request, audit.EXPIRED_FLAG, True)  # logged as "signed out automatically"
                logout(request)  # deletes the session in the database and issues a new, empty one
                # an alert, so it is read out (B01); after signing in, back to the page of the form, not to the
                # address the form was sent to, where keep.js puts the input back
                messages.error(
                    request,
                    _(
                        "You have been signed out after a period of inactivity or because the maximum session length was reached. Please sign in again."
                    ),
                )
                return redirect_to_login(_back_to(request))
            if seen is None or now - seen >= SEEN_RESOLUTION:
                session[SEEN_AT] = now
            offer = _offer(request)
            if offer is not None:
                return offer

        before = _reauthentications(request.session) if hasattr(request, "session") else 0
        response = self.get_response(request)
        if hasattr(request, "session") and _reauthentications(request.session) > before:
            # Same data, new id; the old id stops working at once.
            request.session.cycle_key()
            audit.record(request, "reauthenticated")
        if request.path.startswith("/api/"):
            # ADR-0162: the app changes pages without loading one, so each answer of the API tells the page how
            # long the session still lasts; session.js sets its warning by it
            left = time_left(request)
            if left is not None:
                response["X-Session-Left"] = str(left)
        return response


def end_outside_access(user) -> None:
    """Ends what an outside advisor was allowed (ADR-0191): a token outlives every session, so whoever connected one
    from a session that was not theirs would keep asking after the password changed. Connecting again takes a
    minute."""
    from oauth2_provider.models import get_access_token_model, get_grant_model, get_refresh_token_model

    for model in (get_refresh_token_model(), get_access_token_model(), get_grant_model()):
        model.objects.filter(user=user).delete()

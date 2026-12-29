"""
When a professional account needs the administration's approval
(ADR-0035): a professional sees health data of others, so the profession
must be plausible and the account must not be a person's second self.

* Signed up themselves: always checked.
* Invited by someone who shares: checked when something suggests that the
  person made it for themselves:
  - the address looks like one of the inviting person's own addresses
    (the same mailbox with a "+" suffix or dots, e.g. anna+doc@ and anna@);
  - the first sign-in comes from the same network and browser as the
    invitation (compared once, as a keyed hash, then forgotten).

Only the reason is kept for the administration, never whose data it is
about: the administration sees no health data (ADR-0012).
"""

from __future__ import annotations

from django.utils.crypto import salted_hmac
from django.utils.translation import gettext_noop

from .audit import client_ip

SELF_SIGNUP = gettext_noop("signed up themselves")
SIMILAR_ADDRESS = gettext_noop("the address looks like one of the inviting person's own addresses")
SAME_DEVICE = gettext_noop("first sign-in from the same network and browser as the invitation")


def _mailbox(email: str) -> tuple[str, str]:
    local, _at, domain = email.strip().lower().partition("@")
    local = local.split("+", 1)[0].replace(".", "")
    return local, domain


def similar_address(email: str, own: list[str]) -> bool:
    """The same mailbox as one of ``own`` once "+tags" and dots are ignored."""
    target = _mailbox(email)
    return any(_mailbox(o) == target for o in own if o)


def fingerprint(request) -> str:
    """Keyed hash of the network (as the security log keeps it) and browser."""
    ua = request.META.get("HTTP_USER_AGENT", "") if request is not None else ""
    return salted_hmac("kindly.review.device", f"{client_ip(request)}|{ua}", algorithm="sha256").hexdigest()


def hold(user, reason: str, request=None) -> None:
    """Put a professional account on hold for the administration."""
    from . import audit
    from .models import PENDING

    user.review, user.review_note = PENDING, reason
    user.save(update_fields=["review", "review_note"])
    audit.record(request, "professional_held", user, detail=reason)


def check_first_sign_in(user, request) -> None:
    """At an invited professional's first sign-in: the same device as the
    invitation? Compared once, then the hash is removed either way."""
    if not user.is_professional or not user.invite_fingerprint:
        return
    same = user.invite_fingerprint == fingerprint(request)
    user.invite_fingerprint = ""
    user.save(update_fields=["invite_fingerprint"])
    if same:
        hold(user, SAME_DEVICE, request)

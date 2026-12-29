"""
Privacy notice, imprint and the consent to processing health data (ADR-0103).

Health data may only be processed with an exception of Art. 9 (2) GDPR; for
kindly that is the person's explicit consent (lit. a). A personal account
therefore gives it once, actively and separately from anything else, before
kindly stores anything: the version of the text and the time are kept, and
a new version asks again. Withdrawing it is deleting the account (or single
areas), as easy as giving it. The same step asks for the minimum age.

Professional and administration accounts keep no health data of their own,
so they are not asked.
"""

from __future__ import annotations

from django import forms
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache

# Changes when the privacy notice changes in substance: everybody is asked again.
CONSENT_VERSION = "2026-12-08"
MINIMUM_AGE = 16  # Art. 8 GDPR; Germany kept 16


def needs_consent(user) -> bool:
    return (
        user.is_authenticated
        and not user.is_staff
        and not user.is_superuser
        and not user.accompanies
        and getattr(user, "acting_for", None) is None
        and user.health_consent_version != CONSENT_VERSION
    )


def operator() -> dict:
    return settings.KINDLY_OPERATOR


@never_cache
def privacy(request):
    return render(
        request, "legal/privacy.html", {"operator": operator(), "version": CONSENT_VERSION, "minimum_age": MINIMUM_AGE}
    )


@never_cache
def imprint(request):
    return render(request, "legal/imprint.html", {"operator": operator()})


class ConsentForm(forms.Form):
    health = forms.BooleanField(
        label=_(
            "I consent to %(brand)s storing and processing my health data as described in the privacy notice, "
            "so that I can collect, view and share them. This includes data from the sources I connect and "
            "everything I enter."
        ),
        required=True,
    )
    age = forms.BooleanField(label=_("I am at least 16 years old."), required=True)


@login_required
@never_cache
def consent(request):
    user = request.user
    if not needs_consent(user):
        return redirect("home")
    form = ConsentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user.health_consent_version = CONSENT_VERSION
        user.health_consent_at = timezone.now()
        user.save(update_fields=["health_consent_version", "health_consent_at"])
        return redirect(request.GET.get("next") if _safe(request, request.GET.get("next")) else "home")
    return render(
        request,
        "legal/consent.html",
        {"form": form, "again": bool(user.health_consent_version), "version": CONSENT_VERSION},
    )


def _safe(request, url) -> bool:
    from django.utils.http import url_has_allowed_host_and_scheme

    return bool(url) and url_has_allowed_host_and_scheme(
        url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    )

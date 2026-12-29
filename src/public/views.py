"""
Public pages per target group (Zielgruppen Z0.4, ADR-0122): no sign-in, no cookie, no script, nothing from
another server; the same strict CSP as every page. Reach is only counted on the server, as a sum per week
(core.usage, metric "public"), without address or browser.

The waiting list has no CSRF token on purpose: a token needs a cookie. Abuse is bounded by the double opt-in
(nobody lands on the list without clicking the link in the mail) and a limit per address and hour.
"""

from __future__ import annotations

import hashlib

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import Http404
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from core.brand import name as brand_name
from core.modules import offered_packages

from .models import WaitlistEntry
from .pages import PAGES, PROMISES

PER_HOUR = 5  # waiting list sign-ups per address of the visitor and hour


def _count(page: str) -> None:
    from core.usage import bump

    try:
        bump("public", page)
    except Exception:  # noqa: BLE001 - counting never stops a page
        pass


def _page(key):
    if key not in PAGES or key not in offered_packages():
        raise Http404
    return PAGES[key]


def topic(request, key):
    page = _page(key)
    _count(key)
    return render(
        request,
        "public/topic.html",
        {
            "page": page,
            "promises": PROMISES,
            "waitlist": settings.KINDLY_WAITLIST,
            "others": [p for k, p in PAGES.items() if k != key and k in offered_packages()],
        },
    )


def professionals(request):
    _count("professionals")
    pages = [p for k, p in PAGES.items() if k in offered_packages()]
    return render(
        request,
        "public/professionals.html",
        {"pages": pages, "promises": PROMISES, "waitlist": settings.KINDLY_WAITLIST},
    )


def _limited(request) -> bool:
    from allauth.account.adapter import get_adapter

    visitor = get_adapter().get_client_ip(request) or ""  # behind Caddy, not Caddy itself
    who = hashlib.sha256((visitor + settings.SECRET_KEY[:16]).encode()).hexdigest()[:24]
    key = f"public-waitlist:{who}"
    count = cache.get(key, 0)
    if count >= PER_HOUR:
        return True
    cache.set(key, count + 1, 3600)
    return False


@csrf_exempt
@require_POST
@never_cache
def waitlist(request):
    if not settings.KINDLY_WAITLIST:
        raise Http404
    key = request.POST.get("topic", "")
    topic_key = key if key in PAGES and key in offered_packages() else ""
    email = (request.POST.get("email") or "").strip().lower()[:254]
    if request.POST.get("website"):  # a field people never see; robots fill it
        return render(request, "public/waitlist_sent.html", {"promises": PROMISES})
    try:
        validate_email(email)
    except ValidationError:
        return render(request, "public/waitlist_sent.html", {"invalid": True, "promises": PROMISES}, status=400)
    if _limited(request):
        return render(request, "public/waitlist_sent.html", {"limited": True, "promises": PROMISES}, status=429)
    entry, created = WaitlistEntry.objects.get_or_create(email=email, topic=topic_key)
    if created or (entry.confirmed_at is None and timezone.now() - entry.created_at > timezone.timedelta(hours=1)):
        from allauth.account.adapter import get_adapter

        get_adapter().send_mail(
            "public/email/waitlist",
            email,
            {
                "confirm": request.build_absolute_uri(reverse("public:waitlist_confirm", args=[entry.token])),
                "leave": request.build_absolute_uri(reverse("public:waitlist_leave", args=[entry.token])),
                "topic": PAGES[topic_key].title if topic_key else "",
                "brand": brand_name(),
            },
        )
    _count("waitlist")
    # the same answer whether the address was known or not: nobody learns who is on the list
    return render(request, "public/waitlist_sent.html", {"promises": PROMISES})


@never_cache
def waitlist_confirm(request, token):
    entry = WaitlistEntry.objects.filter(token=token).first()
    if entry is not None and entry.confirmed_at is None:
        entry.confirmed_at = timezone.now()
        entry.save(update_fields=["confirmed_at"])
    return render(
        request,
        "public/waitlist_done.html",
        {
            "confirmed": entry is not None,
            "promises": PROMISES,
            "leave": reverse("public:waitlist_leave", args=[token]) if entry else "",
        },
    )


@csrf_exempt
@never_cache
def waitlist_leave(request, token):
    """Leave the list: the entry is deleted at once (a GET shows the button, a POST deletes)."""
    if request.method == "POST":
        WaitlistEntry.objects.filter(token=token).delete()
        return render(request, "public/waitlist_done.html", {"left": True, "promises": PROMISES})
    return render(request, "public/waitlist_done.html", {"ask_leave": True, "promises": PROMISES})

"""What every page knows about the signed-in person (ADR-0032): the
round sign in the header, with the picture or the initials."""

from __future__ import annotations


def profile(request) -> dict:
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}
    from django.urls import reverse

    from .models import ProfilePicture
    from .picture import initials

    stamp = ProfilePicture.objects.filter(user=user).values_list("updated_at", flat=True).first()
    # a second role behind the same sign-in (ADR-0154): the menu offers the switch
    login = getattr(request, "login_user", None) or user
    two_roles = not (login.is_staff or login.is_superuser) and login.profiles.exists()
    return {
        "simple": getattr(user, "view_mode", "full") == "simple" and not user.accompanies,
        "profile": {
            "initials": initials(user),
            "name": (user.first_name or login.first_name or "").strip(),
            "two_roles": two_roles,
            "mail": login.email,
            "picture": f"{reverse('profile_picture')}?v={int(stamp.timestamp())}" if stamp else "",
        },
    }


def beta(request) -> dict:
    """Beta phase (ADR-0073, ADR-0074): whether open sign-up exists (the sign-in
    page then offers it) and whether the report banner is shown."""
    from django.conf import settings

    user = getattr(request, "user", None)
    invited = False
    if user is not None and not user.is_authenticated and hasattr(request, "session"):
        from .invite_links import SESSION_KEY, pending

        invited = bool(request.session.get(SESSION_KEY)) and pending(request) is not None
    mfa_pending = getattr(request, "kindly_mfa_pending", False)
    from .sessions import time_left

    return {
        "session_left": time_left(request) if user is not None else None,
        "mfa_pending": mfa_pending,
        "mfa_due": getattr(request, "kindly_mfa_due", None),
        "consent_pending": getattr(request, "kindly_consent_pending", False),
        "invited": invited,
        "signup_open": settings.KINDLY_SIGNUP_OPEN,
        "professional_signup_open": settings.KINDLY_PROFESSIONAL_SIGNUP_OPEN,
        "kindly_beta": settings.KINDLY_BETA,
    }

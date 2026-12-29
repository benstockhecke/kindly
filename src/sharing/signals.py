from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver


@receiver(user_logged_in)
def claim_on_sign_in(sender, request, user, **kwargs):
    if user.is_staff or user.is_superuser:
        return  # administration accounts never receive shares (ADR-0012)
    from django.db import DatabaseError

    from core.rls import ensure_subject

    from .context import claim_shares

    try:
        for role in (user, *user.profiles.all()):  # the second role behind the same sign-in too (ADR-0154)
            ensure_subject(role.subject_id)
            claim_shares(role)
    except DatabaseError:
        pass  # tried again when the person opens "shared with me"

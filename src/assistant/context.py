"""Whether the chat button shows on a page, and whether it is ready (ADR-0083)."""


def assistant(request):
    user = getattr(request, "user", None)
    from .views import allowed

    if (
        user is None
        or not allowed(user)
        or getattr(request, "kindly_mfa_pending", False)
        or getattr(user, "acting_for", None)
    ):
        return {}
    from .views import has_second_factor, settings_of

    row = settings_of(user.subject_id)
    second = has_second_factor(user)
    from .views import _ready

    return {
        "assistant_chat": {
            "ready": _ready(row) and second,
            "second_factor": second,
            "proactive": bool(row and row.proactive) and second,
        }
    }

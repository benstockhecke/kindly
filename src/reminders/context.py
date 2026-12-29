"""How many reminders are due now (ADR-0048), for the header on every page."""


def due(request) -> dict:
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated or user.accompanies or user.is_staff or user.is_superuser:
        return {}
    from .service import due as due_now

    try:
        return {"reminders_due": len(due_now(user.subject_id))}
    except Exception:  # noqa: BLE001 - never breaks a page
        return {}

"""Announcements on every page, and for the administration whether the maintenance mode is on (ADR-0146)."""

from __future__ import annotations


def announcements(request) -> dict:
    if request.path.startswith("/static/"):
        return {}
    from .service import for_request

    found = for_request(request)
    user = getattr(request, "user", None)
    admin = user is not None and user.is_authenticated and (user.is_staff or user.is_superuser)
    result = {"announcement_window": next((a for a in found if a.display == "window"), None)}
    result["announcement_strips"] = [a for a in found if a is not result["announcement_window"]]
    if admin:
        from . import maintenance

        result["maintenance_on"] = maintenance.is_on()
    return result

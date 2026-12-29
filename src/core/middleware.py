from django.db import DatabaseError, connections

from .rls import set_session_subject
from .routers import DATABASE


class UserContextMiddleware:
    """
    Set the Row-Level Security context for the duration of a request: the
    pseudonym of the signed-in user, on the connection to the data database.

    Anonymous requests get an empty context and therefore see no data. The
    context is cleared again afterwards, even after an error, because the
    database connection may be reused for the next request of another user.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from django.utils import timezone

        user = getattr(request, "user", None)
        signed_in = user is not None and user.is_authenticated and user.subject_id is not None
        set_session_subject(user.subject_id if signed_in else None)
        if signed_in:
            # "Today" and the times of reminders follow the person's zone (DA-19, ADR-0113).
            from .profile import zone

            timezone.activate(zone(user.subject_id))
        try:
            return self.get_response(request)
        finally:
            timezone.deactivate()
            try:
                set_session_subject(None)
            except DatabaseError:
                # If the context cannot be cleared, the connection must not be
                # reused: close it so the next request starts fresh.
                connections[DATABASE].close()


MAX_BODY = 25 * 1024 * 1024  # as Caddy (S-DH1); a source's archive upload checks its own limit


class RequestSizeMiddleware:
    """Refuses a request whose announced body is larger than kindly takes, before Django reads it (test of
    2026-12-07, S-DH1). Caddy limits it too; this holds when the web process is reached another way."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from django.http import HttpResponse

        try:
            length = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            length = 0
        if length > MAX_BODY and not _source_upload(request.path_info):
            return HttpResponse(status=413)
        return self.get_response(request)


def _source_upload(path: str) -> bool:
    import re

    return bool(re.fullmatch(r"/sources/[a-z0-9_-]+/upload/", path))


class NotAllowedPageMiddleware:
    """Django answers a wrong method (405) with an empty page without title or language: kindly's own page
    instead (test of 2026-12-07, B17, FA-03)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if (
            response.status_code == 405
            and not response.content
            and "text/html" in request.headers.get("Accept", "text/html")
        ):
            from django.shortcuts import render

            page = render(request, "405.html", status=405)
            if response.has_header("Allow"):
                page["Allow"] = response["Allow"]
            return page
        return response


class OpsLogMiddleware:
    """Errors and slow pages in the operations log (ADR-0148): by the page's name (e.g. "values:index"), never its
    address, parameters or who asked."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        import time

        from django.conf import settings

        started = time.monotonic()
        response = self.get_response(request)
        took = int((time.monotonic() - started) * 1000)
        if took >= settings.KINDLY_SLOW_REQUEST_MS and not request.path.startswith("/static/"):
            from .oplog import record

            record("slow", _page_name(request), "ok", duration_ms=took)
        return response

    def process_exception(self, request, exception):
        from .oplog import FAILED, error_code, record

        record("error", _page_name(request), FAILED, code=error_code(exception))
        return None


def _page_name(request) -> str:
    match = getattr(request, "resolver_match", None)
    return (match.view_name if match else "") or "?"

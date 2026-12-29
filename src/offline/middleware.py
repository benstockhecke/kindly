"""
Two small rules of offline use (ADR-0163):

* ``OnceMiddleware``: an entry made without a network carries ``X-Kindly-Once`` (its own id). The server takes it
  once; sent again because an answer got lost, it is answered "taken" without doing it again.
* ``ForgetOnSignOutMiddleware``: signing out deletes what the site keeps in the browser (``Clear-Site-Data``),
  so the encrypted offline copy does not stay behind for the next person on the device.
"""

from __future__ import annotations

import uuid

from django.http import JsonResponse

CHANGING = {"POST", "PUT", "PATCH", "DELETE"}
HEADER = "HTTP_X_KINDLY_ONCE"


class OnceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        raw = request.META.get(HEADER)
        if not raw or request.method not in CHANGING or not request.path_info.startswith("/api/v1/"):
            return self.get_response(request)
        from .service import person_may, take, taken

        try:
            key = uuid.UUID(raw)
        except ValueError:
            return JsonResponse({"detail": "X-Kindly-Once is not an id"}, status=400)
        if not person_may(request.user):
            return self.get_response(request)  # the call itself says no
        subject_id = request.user.subject_id
        if taken(subject_id, key):
            return JsonResponse({"saved": True, "said": [], "repeated": True})
        response = self.get_response(request)
        if 200 <= response.status_code < 300:
            take(subject_id, key)
        return response


class ForgetOnSignOutMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.method == "POST" and request.path_info == _sign_out() and response.status_code in (200, 302, 303):
            response["Clear-Site-Data"] = '"storage"'
        return response


def _sign_out() -> str:
    from django.urls import reverse

    return reverse("account_logout")

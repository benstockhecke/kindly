"""Pages of a module that is switched off lead to the modules page (ADR-0058)."""

from django.shortcuts import redirect
from django.urls import Resolver404, resolve

from .registry import owners
from .service import active


class ModuleMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if (
            user is not None
            and user.is_authenticated
            and not user.accompanies
            and not user.is_staff
            and not user.is_superuser
        ):
            try:
                match = resolve(request.path_info)
            except Resolver404:
                match = None
            if match is not None:
                needed = owners(match.namespace, match.url_name)
                if needed and not (set(needed) & active(user)):
                    return redirect(f"/settings/modules/?missing={needed[0]}")
                # only the sum of accounts per function and week (Zielgruppen Z0.2, ADR-0122)
                from core.usage import feature_of, mark

                if request.method == "GET":
                    mark(request, feature_of(match.namespace, match.url_name))
        return self.get_response(request)

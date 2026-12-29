"""
Re-authentication for the account one signed in with (ADR-0154).

allauth's ``reauthentication_required`` asks ``request.user``. While a second
role (a profile, accounts.profiles) is active, that is an account without
password; the confirmation belongs to the sign-in and counts for every role of
the session. These two do the same check with the sign-in
(``request.login_user``, set by accounts.profiles.ProfileMiddleware).
"""

from functools import wraps


def reauthentication_required(function=None, allow_get=False, **kwargs):
    """allauth's decorator, checked for the account one signed in with: a profile has no password of its own, and
    the confirmation of the sign-in counts for every role of this session."""
    from allauth.account.decorators import reauthentication_required as allauth_required

    def decorator(view):
        checked = allauth_required(allow_get=allow_get, **kwargs)(lambda request, *a, **kw: None)

        @wraps(view)
        def wrapper(request, *args, **kw):
            login = getattr(request, "login_user", None)
            if login is not None and request.user is not login:
                profile, request.user = request.user, login
                checked(request, *args, **kw)  # raises ReauthenticationRequired: allauth then asks the sign-in
                request.user = profile
            else:
                checked(request, *args, **kw)
            return view(request, *args, **kw)

        return wrapper

    return decorator(function) if function is not None else decorator


def raise_if_reauthentication_required(request) -> None:
    """The same check without decorator (uploads, sources.views)."""
    from allauth.account.internal.flows import reauthentication

    login = getattr(request, "login_user", None)
    if login is not None and request.user is not login:
        profile, request.user = request.user, login
        reauthentication.raise_if_reauthentication_required(request, app="")
        request.user = profile
    else:
        reauthentication.raise_if_reauthentication_required(request, app="")


def fresh_for_api(request) -> None:
    """The same check for a call of the API (ADR-0162): answered with 401 when the sign-in is not fresh. The app
    then loads its page again, and the page's own check (``reauthentication_required`` on its shell) asks for the
    password. Nothing is kept of the refused call."""
    from allauth.core.exceptions import ReauthenticationRequired
    from ninja.errors import HttpError

    try:
        raise_if_reauthentication_required(request)
    except ReauthenticationRequired:
        raise HttpError(401, "a fresh sign-in is needed") from None

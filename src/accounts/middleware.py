from allauth.mfa.models import Authenticator
from allauth.mfa.utils import is_mfa_enabled
from django.conf import settings
from django.shortcuts import redirect
from django.urls import Resolver404, resolve
from django.utils import timezone, translation

from . import policy

# A real second factor. Recovery codes alone do not count: they exist only as
# a fallback for a lost authenticator.
SECOND_FACTOR_TYPES = [Authenticator.Type.TOTP, Authenticator.Type.WEBAUTHN]
PRO_MFA_GRACE_DAYS = 14


def professional_must(user) -> bool:
    """An approved professional account must have a second factor (ADR-0158); one in review waits, a relative
    account is only advised to (E9)."""
    return getattr(user, "account_type", "") == "professional" and getattr(user, "professional_approved", False)


def mfa_due(user):
    """From when: 14 days after the rule took effect (``KINDLY_PRO_MFA_FROM``) or after the account was made,
    whichever is later."""
    from datetime import datetime, time, timedelta

    start = datetime.combine(settings.KINDLY_PRO_MFA_FROM, time(0), tzinfo=timezone.get_current_timezone())
    return max(start, user.date_joined) + timedelta(days=PRO_MFA_GRACE_DAYS)


# Pages an account that needs MFA but has none may still use: setting up MFA itself,
# confirming the email address, re-authenticating and signing out.
MFA_SETUP_URL_NAMES = frozenset(
    {
        "mfa_index",
        "mfa_activate_totp",
        "mfa_add_webauthn",
        "mfa_view_recovery_codes",
        "mfa_generate_recovery_codes",
        "mfa_download_recovery_codes",
        "account_reauthenticate",
        "mfa_reauthenticate",
        "mfa_reauthenticate_webauthn",
        "account_logout",
        "account_confirm_email",
        "account_email_verification_sent",
        "session_keep_alive",
    }
)


class RequireMFAMiddleware:
    """
    Enforce MFA for admins (staff and superusers) always, and for everybody
    when the security settings say so (``SecurityPolicy.require_mfa_for_all``).

    allauth asks for the second factor at login once one is set up, but it has
    no notion of "mandatory". An account that must have a second factor but has
    none yet is therefore confined to the MFA setup pages until it has one.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = (
            getattr(request, "login_user", None) or request.user
        )  # the second factor belongs to the sign-in (ADR-0154)
        required = user.is_authenticated and (
            user.is_staff or user.is_superuser or policy.current().require_mfa_for_all
        )
        request.kindly_mfa_due = None
        if user.is_authenticated and not required and professional_must(user):
            # ADR-0158 (E9): approved professional accounts read the health data of others; after a transition of
            # 14 days with a banner, only with a second factor
            due = mfa_due(user)
            if timezone.now() >= due:
                required = True
            elif not is_mfa_enabled(user, types=SECOND_FACTOR_TYPES):
                request.kindly_mfa_due = due
        pending = required and not is_mfa_enabled(user, types=SECOND_FACTOR_TYPES)
        # Read by base.html: while the second factor is missing, every other
        # page leads back here, so the page says why and shows no menu whose
        # links would only bounce back (that looked like dead links).
        request.kindly_mfa_pending = bool(pending)
        if pending and not self._is_allowed(request.path_info):
            return redirect("mfa_index")
        return self.get_response(request)

    @staticmethod
    def _is_allowed(path: str) -> bool:
        if path.startswith("/" + settings.STATIC_URL.lstrip("/")):
            return True
        try:
            return resolve(path).url_name in MFA_SETUP_URL_NAMES
        except Resolver404:
            return False


# Pages a person may use before consenting to the processing of health data (ADR-0103): the
# consent itself, what it is about, signing out, and taking everything back (export, deletion).
CONSENT_FREE_URL_NAMES = MFA_SETUP_URL_NAMES | frozenset(
    {
        "consent",
        "privacy",
        "imprint",
        "version",
        "export_data",
        "delete_account",
        "set_language",
        "account_login",
        "favicon",
        "profile_switch",
    }
)


class RequireConsentMiddleware:
    """A personal account without the current consent reaches only the consent step: without it,
    kindly stores no health data (ADR-0103)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from .legal import needs_consent

        pending = needs_consent(request.user) and not getattr(request, "kindly_mfa_pending", False)
        request.kindly_consent_pending = pending  # base.html: no menu whose links would only lead back here
        if pending and not self._is_allowed(request.path_info):
            from urllib.parse import urlencode

            from django.urls import reverse

            if request.method == "GET":
                return redirect(f"{reverse('consent')}?{urlencode({'next': request.get_full_path()})}")
            return redirect("consent")
        return self.get_response(request)

    @staticmethod
    def _is_allowed(path: str) -> bool:
        if path.startswith("/" + settings.STATIC_URL.lstrip("/")) or path.startswith("/i18n/"):
            return True
        try:
            return resolve(path).url_name in CONSENT_FREE_URL_NAMES
        except Resolver404:
            return False


# The pages of one's own account (ADR-0012, ADR-0141): signing in and out, password, email, second factor,
# sessions, fresh sign-in, the own security log, profile (name, picture, language, time zone, form of address),
# the legal texts and the technical addresses every page needs. allauth's pages all start with "account_",
# "mfa_" or "usersessions_".
ACCOUNT_URL_NAMES = frozenset(
    {
        "version",
        "favicon",
        "privacy",
        "imprint",
        "consent",
        "address_choice",
        "session_keep_alive",
        "personal_settings",
        "profile_picture",
        "security_log",
        "tour_done",  # the interactive introduction was seen (modules/tour.py): a flag of the own account
    }
)
ACCOUNT_URL_PREFIXES = ("account_", "mfa_", "usersessions_")

# What an admin account reaches: the administration and its own account. Everything else, today's user area
# and every module added later, leads back to the administration (fail-closed, ADR-0141).
ADMIN_NAMESPACES = frozenset({"administration", "admin"})

# What a professional account reaches (ADR-0033, ADR-0141): the people it accompanies, its own start page, its
# own account with practice, data download and deletion, a link a person sent it, the beta's report form and
# closing an announcement (ADR-0146). The personal area, today's and every later module, is closed.
PROFESSIONAL_NAMESPACES = frozenset({"care", "guest", "feedback", "notices"})
PROFESSIONAL_URL_NAMES = frozenset(
    {
        "home",
        "practice",
        "export_data",
        "export_download",
        "delete_account",
        "notification_settings",  # ADR-0149
        "profile_switch",
    }
)  # ADR-0154
# arranging its own start page (ADR-0035); quick entry and soreness on the same prefix are personal
PROFESSIONAL_PAGES = frozenset({("home", "save"), ("home", "add"), ("home", "settings")})


def is_account_page(match) -> bool:
    name = match.url_name or ""
    return not match.namespace and (name in ACCOUNT_URL_NAMES or name.startswith(ACCOUNT_URL_PREFIXES))


def admin_may_reach(match) -> bool:
    return bool(match.namespaces) and match.namespaces[0] in ADMIN_NAMESPACES or is_account_page(match)


def professional_may_reach(match) -> bool:
    return (
        match.namespace in PROFESSIONAL_NAMESPACES
        or is_account_page(match)
        or (not match.namespace and match.url_name in PROFESSIONAL_URL_NAMES)
        or (match.namespace, match.url_name) in PROFESSIONAL_PAGES
    )


def _resolve(path: str):
    try:
        return resolve(path)
    except Resolver404:
        return None  # a 404 either way


def is_admin_account(user) -> bool:
    return user.is_authenticated and (user.is_staff or user.is_superuser)


class AdminAccountsAdministrateOnlyMiddleware:
    """
    Keep administration and use apart: an admin account reaches the
    administration and the pages that secure its own account (password, MFA,
    sessions, email, language), nothing else: a list of what is allowed, so
    that a new module is closed until someone opens it on purpose (ADR-0141).
    A person who also wants to use kindly has a separate, normal account.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if is_admin_account(request.user):
            match = _resolve(request.path_info)
            if match is not None and not admin_may_reach(match):
                return redirect("administration:index")
        return self.get_response(request)


class ProfessionalsAccompanyOnlyMiddleware:
    """
    A professional account (ADR-0033) has no own health data: it reaches the
    view of the people it accompanies (``care``) and the pages of its own
    account, never the personal area; again a list of what is allowed (ADR-0141).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if user.is_authenticated and getattr(user, "accompanies", False) and not is_admin_account(user):
            match = _resolve(request.path_info)
            if match is not None:
                waiting = not user.accompanying_approved  # ADR-0035: nobody's data before approval
                if waiting and (match.namespace == "care" or match.url_name == "home") and match.url_name != "waiting":
                    return redirect("care:waiting")
                if not professional_may_reach(match):
                    return redirect("home")
        return self.get_response(request)


class UserLanguageMiddleware:
    """Activate the language chosen in the user's personal settings, and for German the account's form of
    address: "Sie" is a catalogue of its own (ADR-0111)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from .address import language_for

        user = request.user
        if user.is_authenticated:
            language = language_for(user)
            translation.activate(language)
            request.LANGUAGE_CODE = language
        return self.get_response(request)


class AskAddressMiddleware:
    """Professionals who signed up before the choice existed are asked once how kindly should address them
    (decision 5.2): until they answer, only that page (and signing out) is reachable."""

    FREE = MFA_SETUP_URL_NAMES | frozenset(
        {"address_choice", "consent", "privacy", "imprint", "version", "favicon", "set_language"}
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if (
            user.is_authenticated
            and getattr(user, "is_professional", False)
            and not user.address_asked
            and not request.path_info.startswith("/" + settings.STATIC_URL.lstrip("/"))
        ):
            match = self._resolve(request.path_info)
            if match is None or match.url_name not in self.FREE:
                return redirect("address_choice")
        return self.get_response(request)

    @staticmethod
    def _resolve(path):
        try:
            return resolve(path)
        except Resolver404:
            return None

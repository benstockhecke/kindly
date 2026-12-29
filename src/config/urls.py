from functools import wraps

from allauth.account.decorators import reauthentication_required, secure_admin_login
from allauth.account.views import email as allauth_email
from allauth.usersessions.views import list_usersessions
from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.urls import include, path, re_path
from django.utils.translation import gettext_lazy as _

from accounts import invite_links, legal, practices, sessions, views
from accounts.fresh_mfa import fresh_mfa_required
from accounts.signup import ProfessionalSignupView
from api.root import api
from core import spa
from core import views as core_views
from home import hubs
from home import views as home_views
from mind import views as mind_views
from modules import tour, welcome
from modules.themes import THEMES
from offline import views as offline_views
from sharing import care

# The Django admin must not have its own password-only login form: anonymous
# visitors go to allauth's login (email verification, MFA, rate limits),
# signed-in non-admins get 403. With login_required alone, a signed-in normal
# user was shown Django's admin login form and could sign in as an admin
# there without the second factor (ASVS 6.3.4, found 2026-12-01).
admin.site.login = secure_admin_login(admin.site.login)


# Only accounts with all permissions reach Django's admin (ADR-0141, E3): it knows neither the fresh sign-in nor
# the security log, and its actions are open to everyone with a right to view. Every other account gets 403 at
# once, never Django's password-only login form.
def _all_permissions(request) -> bool:
    return request.user.is_active and request.user.is_superuser


def _only_with_all_permissions(admin_view):
    def wrapped(view, cacheable=False):
        inner = admin_view(view, cacheable)

        @wraps(view)
        def checked(request, *args, **kwargs):
            if request.user.is_authenticated and not _all_permissions(request):
                raise PermissionDenied
            return inner(request, *args, **kwargs)

        return checked

    return wrapped


admin.site.has_permission = _all_permissions
admin.site.admin_view = _only_with_all_permissions(admin.site.admin_view)
admin.site.login = _only_with_all_permissions(lambda view, cacheable=False: view)(admin.site.login)

# Administration only, separate from the user area (ADR-0012): own title, no
# "view site" link (admin accounts do not use the user area).
admin.site.site_header = _("%(brand)s administration")
admin.site.site_title = _("%(brand)s administration")
admin.site.index_title = _("Administration")
admin.site.site_url = None
# Django's own password change form would bypass allauth (its checks, its
# notices); the administration uses kindly's account pages instead.
admin.site.password_change = lambda request, extra_context=None: redirect("account_change_password")


def _administration_pages():
    from accounts.administration_urls import urlpatterns as accounts_pages
    from modules.administration_urls import urlpatterns as block_pages
    from notices.administration_urls import urlpatterns as notice_pages

    return [*accounts_pages, *block_pages, *notice_pages]


def _advisor_urls():
    """An outside advisor (ADR-0191): MCP at /mcp, its sign-in by OAuth 2.1 (django-oauth-toolkit)."""
    from oauth2_provider import views as oauth

    from assistant import mcp

    return [
        path("mcp", mcp.endpoint, name="mcp"),
        path("mcp/", mcp.endpoint),
        path(".well-known/oauth-protected-resource", mcp.resource_metadata, name="oauth_resource"),
        path(".well-known/oauth-protected-resource/mcp", mcp.resource_metadata),
        path(".well-known/oauth-authorization-server", mcp.server_metadata, name="oauth_server"),
        path(".well-known/oauth-authorization-server/mcp", mcp.server_metadata),
        path(
            "o/",
            include(
                (
                    [
                        path("authorize/", mcp.authorize_view(), name="authorize"),
                        path("token/", oauth.TokenView.as_view(), name="token"),
                        path("revoke_token/", oauth.RevokeTokenView.as_view(), name="revoke-token"),
                        path("register/", mcp.register, name="register"),
                    ],
                    "oauth2_provider",
                )
            ),
        ),
    ]


urlpatterns = [
    *_advisor_urls(),
    # ADR-0162: the API of the app, its service worker (scope: the whole site) and the page without a network
    path("api/v1/", api.urls),
    path("sw.js", spa.service_worker, name="service_worker"),
    path("offline/", spa.offline, name="offline"),
    path("offline/app/", spa.offline_app, name="offline_app"),  # ADR-0163
    path("", home_views.home, name="home"),
    path("version/", core_views.version, name="version"),  # ADR-0077
    path("notices/", include("notices.urls")),  # ADR-0146
    path("favicon.ico", core_views.favicon, name="favicon"),  # browsers ask for it without a link (DR-01)
    path("privacy/", legal.privacy, name="privacy"),  # ADR-0103
    path("imprint/", legal.imprint, name="imprint"),
    path("consent/", legal.consent, name="consent"),
    path("settings/address/", views.address_choice, name="address_choice"),  # ADR-0111
    path("session/keep-alive/", sessions.keep_alive, name="session_keep_alive"),  # B01
    path("welcome/", welcome.welcome, name="welcome"),  # ADR-0079
    path("tour/done/", tour.done, name="tour_done"),  # the interactive introduction was seen (ADR-0193)
    path("fuer/", include("public.urls")),
    path("consumption/", include("consumption.urls")),  # Zielgruppen Z2
    path("headache/", include("headache.urls")),  # Zielgruppen Z3
    path("ill/", include("illness.urls")),  # ADR-0164
    path("focus/", include("focus.urls")),  # Zielgruppen Z6
    path("energy/", include("energy.urls")),  # Zielgruppen Z7
    path("shifts/", include("shifts.urls")),  # Zielgruppen Z9
    path("recovery/", include("recovery.urls")),  # Zielgruppen Z10
    path("glucose/", include("glucose.urls")),  # Zielgruppen Z11
    path("start/", include("home.urls")),
    path("start/<str:key>/", welcome.start, name="start_topic"),  # entrance of one topic (Zielgruppen Z0.1)
    path("settings/", views.personal_settings, name="personal_settings"),
    path("settings/notifications/", views.notification_settings, name="notification_settings"),  # ADR-0149
    path("settings/picture/", views.profile_picture, name="profile_picture"),
    path("settings/view/", views.view_mode, name="view_mode"),
    path("settings/practice/", practices.manage, name="practice"),
    path("settings/modules/", include("modules.urls")),
    path("settings/offline/", offline_views.setup, name="offline_setup"),  # ADR-0163
    path("proxy/end/", care.act_end, name="proxy_end"),
    path("folder/", hubs.folder, name="folder"),
    path("enter/", hubs.entry, name="entry"),
    path("help/", hubs.help_page, name="help"),
    path("topics/", hubs.themes, name="themes"),
    *[path(f"topics/{t.key}/", hubs.theme, {"key": t.key}, name=t.url_name) for t in THEMES if not t.page],
    path("people/", hubs.people, name="people"),
    path("folder/", include("visit.urls")),
    path("settings/export/", views.export_data, name="export_data"),
    path("settings/export/<uuid:uid>/", views.export_download, name="export_download"),
    path("settings/security-log/", views.security_log, name="security_log"),
    path("settings/this-device/", views.this_device, name="this_device"),
    path("settings/delete-account/", views.delete_own_account, name="delete_account"),
    path("settings/role/", views.switch_role, name="profile_switch"),  # ADR-0154
    path("sources/", include("sources.urls")),
    path("sharing/", include("sharing.urls")),
    path("values/", include("health.urls")),
    path("analysis/", include("analysis.urls")),
    path("mind/", include("mind.urls")),
    # the diary's old addresses (ADR-0042) lead to their new place (ADR-0045)
    re_path(r"^diary/(?P<rest>.*)$", mind_views.old_address),
    path("contacts/", include("contacts.urls")),
    path("reminders/", include("reminders.urls")),
    path("medications/", include("meds.urls")),
    path("questionnaires/", include("questionnaires.urls")),
    path("plan/", include("careplan.urls")),
    path("women/", include("women.urls")),
    path("selfcare/", include("selfcare.urls")),
    path("goals/", include("goals.urls")),
    path("documents/", include("documents.urls")),
    path("calendar/", include("planner.urls")),
    # Ending sessions only after a fresh login (ASVS 7.5.2); same URL and
    # name as allauth's page, which this one shadows.
    path("accounts/sessions/", reauthentication_required(list_usersessions), name="usersessions_list"),
    path("accounts/signup/professional/", ProfessionalSignupView.as_view(), name="signup_professional"),
    # Changing the email address with a second factor: only right after it
    # was asked again (ADR-0078); same URL and name as allauth's page.
    path("accounts/email/", fresh_mfa_required(allauth_email), name="account_email"),
    # Invitation links (ADR-0073): noted in the session, then on to sign-up.
    path("invite/<str:token>/", invite_links.accept, name="invite_link"),
    # Reports from the beta banner (ADR-0074).
    path("feedback/", include("feedback.urls")),
    path("assistant/", include("assistant.urls")),
    path("accounts/", include("allauth.urls")),
    path("care/", include("sharing.care_urls")),
    path("s/", include("sharing.guest_urls")),
    # kindly's administration (ADR-0012) and, behind it, Django's admin as the
    # technical administration for unusual cases.
    # the catalogue of building blocks and themes (ADR-0143) belongs to the same namespace
    path("administration/", include((_administration_pages(), "administration"))),
    path("admin/", admin.site.urls),
]

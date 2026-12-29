from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from .models import AccountEmail, AccountSession, SecondFactor, SecurityPolicy, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """
    User administration without passwords: admins never see or set a user's
    password. New accounts are created by invitation only.

    Only for accounts with all permissions, and without side ways (ADR-0141, E3): kind of account, lock and roles
    are read-only here, there are no actions and no deletion. kindly's administration does all of that, with a
    fresh sign-in, ended sessions and an entry in the security log.
    """

    ordering = ["email"]
    list_display = ["email", "is_staff", "is_active", "last_login", "date_joined"]
    search_fields = ["email"]
    fieldsets = [
        (None, {"fields": ["email", "language"]}),
        (_("Permissions"), {"fields": ["is_active", "is_staff", "is_superuser", "groups", "user_permissions"]}),
        (_("Important dates"), {"fields": ["last_login", "date_joined"]}),
    ]
    readonly_fields = [
        "is_active",
        "is_staff",
        "is_superuser",
        "groups",
        "user_permissions",
        "last_login",
        "date_joined",
    ]
    actions = None

    def has_add_permission(self, request):
        # Accounts are created via the invitation in kindly's administration.
        return False

    def has_delete_permission(self, request, obj=None):
        return False  # deleting an account: kindly's administration (fresh sign-in, all its data)

    def changelist_view(self, request, extra_context=None):
        extra_context = {**(extra_context or {}), "invite_url": reverse("administration:invite")}
        return super().changelist_view(request, extra_context)


@admin.register(SecurityPolicy)
class SecurityPolicyAdmin(admin.ModelAdmin):
    """The security settings: a single entry, opened directly. Read-only here; they are changed under
    /administration/security/, with a fresh sign-in and an entry in the security log (ADR-0141)."""

    fieldsets = [
        (_("Second factor"), {"fields": ["require_mfa_for_all"]}),
        (_("Passwords"), {"fields": ["check_breached_passwords"]}),
        (_("Sessions"), {"fields": ["session_idle_minutes", "session_max_hours", "trusted_device_days"]}),
    ]
    readonly_fields = ["updated_at"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        obj, _created = SecurityPolicy.objects.get_or_create(pk=1)
        return redirect("admin:accounts_securitypolicy_change", obj.pk)


# --- One group "Users and security" (ADR-0012) -------------------------------------
# allauth's admin pages under kindly's names, next to users and security
# settings. Groups are not used by kindly (no group permissions).

from allauth.account.admin import EmailAddressAdmin  # noqa: E402
from allauth.account.models import EmailAddress  # noqa: E402
from allauth.mfa.admin import AuthenticatorAdmin  # noqa: E402
from allauth.mfa.models import Authenticator  # noqa: E402
from allauth.usersessions.admin import UserSessionAdmin  # noqa: E402
from allauth.usersessions.models import UserSession  # noqa: E402
from django.contrib.auth.models import Group  # noqa: E402

for model in (EmailAddress, Authenticator, UserSession, Group):
    if admin.site.is_registered(model):
        admin.site.unregister(model)


class NoAddMixin:
    # Sessions come from signing in, second factors from setting them up;
    # creating them by hand in the administration makes no sense.
    def has_add_permission(self, request):
        return False


class ViewOnlyMixin(NoAddMixin):
    # Ending sessions and removing a second factor: kindly's administration, with a fresh sign-in and the
    # security log (ADR-0141); here only to look at.
    actions = None

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(AccountEmail, EmailAddressAdmin)
admin.site.register(SecondFactor, type("SecondFactorAdmin", (ViewOnlyMixin, AuthenticatorAdmin), {}))
admin.site.register(AccountSession, type("AccountSessionAdmin", (ViewOnlyMixin, UserSessionAdmin), {}))

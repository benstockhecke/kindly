from allauth.account.adapter import DefaultAccountAdapter
from django.conf import settings
from django.http import HttpRequest
from django.urls import reverse


class AccountAdapter(DefaultAccountAdapter):
    """Project-specific hooks into allauth. All security logic stays in allauth."""

    def is_open_for_signup(self, request: HttpRequest) -> bool:
        # Accounts are created by invitation: by email, or with an invitation
        # link noted in the session (ADR-0073). Open self-registration can be
        # switched on later (KINDLY_SIGNUP_OPEN, and for professionals
        # KINDLY_PROFESSIONAL_SIGNUP_OPEN; ADR-0033).
        from .invite_links import pending

        professional = getattr(request, "kindly_professional_signup", False)
        link = pending(request)
        if link is not None and (link.account_type == link.PROFESSIONAL) == professional:
            return True
        if professional:
            from .signup import professional_signup_open

            return professional_signup_open()
        return settings.KINDLY_SIGNUP_OPEN

    def save_user(self, request, user, form, commit=True):
        """Self-registration: count the invitation link it came with. Open
        registration (if switched on) needs no link."""
        from .invite_links import claim, pending, record

        professional = getattr(request, "kindly_professional_signup", False)
        link = pending(request)
        if link is not None and (link.account_type == link.PROFESSIONAL) == professional:
            link = claim(request)
        elif not (settings.KINDLY_SIGNUP_OPEN if not professional else _professional_open()):
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied("sign-up needs an invitation")
        else:
            link = None
        if professional:  # the kind is set before the account exists and never changes (ADR-0142)
            from .models import PROFESSIONAL

            user.account_type = PROFESSIONAL
        user = super().save_user(request, user, form, commit=commit)
        if link is not None and user.pk:
            record(link, user)
        return user

    def send_mail(self, template_prefix, email, context):
        """Every mail in the language and form of address of the account it goes to (ADR-0111)."""
        from django.contrib.auth import get_user_model
        from django.utils import translation

        from .address import language_for

        user = context.get("user")
        if user is None or not hasattr(user, "address"):
            user = get_user_model().objects.filter(email__iexact=email).first()
        if user is None:
            return super().send_mail(template_prefix, email, context)
        with translation.override(language_for(user)):
            return super().send_mail(template_prefix, email, context)

    def get_login_redirect_url(self, request: HttpRequest) -> str:
        # Admin accounts go straight to the administration (ADR-0012).
        user = request.user
        if user.is_authenticated and (user.is_staff or user.is_superuser):
            return reverse("administration:index")
        if user.is_authenticated and getattr(user, "accompanies", False):
            return reverse("home") if user.accompanying_approved else reverse("care:waiting")
        return super().get_login_redirect_url(request)


def _professional_open() -> bool:
    from .signup import professional_signup_open

    return professional_signup_open()

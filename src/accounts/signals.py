from allauth.account.models import EmailAddress
from allauth.account.signals import password_changed, password_reset
from allauth.mfa.signals import authenticator_added, authenticator_removed, authenticator_reset
from django.conf import settings
from django.contrib import messages
from django.db.models.signals import post_save, pre_delete
from django.dispatch import receiver
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext as _

from core.models import Subject
from core.rls import ensure_subject, subject_context


@receiver(password_reset)
def verify_email_on_password_set(sender, request, user, **kwargs):
    """
    Treat a successful set-password link as email verification.

    The link was mailed to the account's address, so following it proves
    control of that mailbox. This saves invited users a second confirmation
    mail. It only applies when the account has exactly one address; with
    several we cannot tell which one received the link.
    """
    addresses = list(EmailAddress.objects.filter(user=user))
    if len(addresses) == 1 and not addresses[0].verified:
        address = addresses[0]
        address.verified = True
        address.save(update_fields=["verified"])


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_subject(sender, instance, created, raw=False, **kwargs):
    """Every account gets its pseudonym in the data database (ADR-0008).

    Not atomic with the account: if this fails, the account still exists and
    the subject is created later on first use (core.rls.ensure_subject). An
    unused subject row identifies nobody.
    """
    if created and not raw:
        ensure_subject(instance.subject_id)


@receiver(pre_delete, sender=settings.AUTH_USER_MODEL)
def delete_subject(sender, instance, **kwargs):
    """Delete all data of an account *before* the account itself.

    Applies to every way of deleting an account (self-service, admin pages,
    shell). There is no foreign key between the two databases, so this is the
    cascade: deleting the subject makes PostgreSQL delete all of its rows. If
    it fails, the exception aborts the deletion of the account, which can then
    be retried; data without an account never remains.
    """
    for profile in instance.profiles.all():  # a second role behind this sign-in goes with it (ADR-0154)
        profile.delete()
    with subject_context(instance.subject_id):
        Subject.objects.filter(pk=instance.subject_id).delete()


@receiver(authenticator_added)
@receiver(authenticator_removed)
@receiver(authenticator_reset)
def offer_to_end_other_sessions(sender, request, user, **kwargs):
    """ASVS 7.4.3: after a change of a second factor, offer to end all other
    sessions. (After a password change, Django ends them anyway: their stored
    password hash no longer matches.)"""
    if request is not None:
        messages.info(
            request,
            format_html(
                '{} <a href="{}">{}</a>',
                _("Your two-factor authentication has changed."),
                reverse("usersessions_list"),
                _("Sign out your other sessions?"),
            ),
        )


@receiver(password_changed)
def tell_about_ended_sessions(sender, request, user, **kwargs):
    if request is not None:
        messages.info(request, _("All your other sessions have been signed out."))


@receiver(password_reset)
def check_invited_professional_on_password_set(sender, request, user, **kwargs):
    """ADR-0035: the first thing an invited professional does is to follow the
    link and choose a password; compare that device with the invitation."""
    from .review import check_first_sign_in

    check_first_sign_in(user, request)


def check_invited_professional_on_sign_in(sender, request, user, **kwargs):
    from .review import check_first_sign_in

    check_first_sign_in(user, request)


from django.contrib.auth.signals import user_logged_in  # noqa: E402

user_logged_in.connect(check_invited_professional_on_sign_in, dispatch_uid="kindly-professional-first-sign-in")


def start_in_own_role(sender, request, user, **kwargs):
    """Every sign-in starts in the role one signs in with (ADR-0154)."""
    if request is not None and hasattr(request, "session"):
        request.session.pop("profile", None)


user_logged_in.connect(start_in_own_role, dispatch_uid="kindly-profile-on-sign-in")


@receiver(password_changed)
@receiver(password_reset)
def end_trusted_devices(sender, request, user, **kwargs):
    """A new password ends every trusted device but the one in use (ADR-0184): whoever knew the old one and
    trusted a device with it is out."""
    from .sessions import end_outside_access, end_trusted_sessions

    session = getattr(request, "session", None)
    end_trusted_sessions(user, keep_key=getattr(session, "session_key", "") or "")
    end_outside_access(user)

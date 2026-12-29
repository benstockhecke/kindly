from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.test import RequestFactory

from accounts import invitations
from accounts.invitations import InvitationError, invitation_url, invite_user


def administration_usable() -> bool:
    """An account with all permissions that can sign in: then administration accounts are made only there."""
    return (
        get_user_model()
        .objects.filter(account_type="admin", is_superuser=True, is_active=True, deletion_requested_at__isnull=True)
        .exclude(password__startswith="!")
        .exists()
    )


class Command(BaseCommand):
    help = (
        "Create an account and send an invitation email with a set-password link; or, for an invited "
        "account that has no password yet, send it again (--resend) or only print the link (--link)."
    )

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("--staff", action="store_true", help="Make the account an admin (MFA mandatory).")
        parser.add_argument("--superuser", action="store_true", help="Admin with all permissions (implies --staff).")
        parser.add_argument(
            "--grant",
            action="store_true",
            help="An existing administration account: give it all permissions (--superuser). The kind "
            "of an account never changes (ADR-0142): a person's account cannot become an admin.",
        )
        parser.add_argument(
            "--resend",
            action="store_true",
            help="The account exists already (e.g. the first mail failed): send the invitation again.",
        )
        parser.add_argument(
            "--link",
            action="store_true",
            help="Send no mail; print the set-password link (valid one day, works once) to pass on.",
        )

    def handle(self, *args, email, staff, superuser, resend, link, grant, **options):
        if (staff or superuser or grant) and administration_usable():
            raise CommandError(
                "Administration accounts are set up in the administration (ADR-0143). The server "
                "command is only for the first one, or when no account with all permissions can sign "
                "in any more."
            )
        if not settings.ALLOWED_HOSTS:
            raise CommandError("DJANGO_ALLOWED_HOSTS must be set to build the invitation link.")
        # The link needs scheme and host; outside a web request we build a
        # request for the first configured host.
        request = RequestFactory().get("/", secure=True, HTTP_HOST=settings.ALLOWED_HOSTS[0])
        if grant:
            user = get_user_model().objects.filter(email__iexact=email.strip()).first()
            if user is None or not superuser:
                raise CommandError("--grant needs an existing administration account and --superuser.")
            if user.account_type != "admin":
                raise CommandError(
                    "This is no administration account, and the kind of an account never changes "
                    "(ADR-0142). Invite the admin with an address of their own."
                )
            user.is_superuser = True
            user.save(update_fields=["is_superuser"])
            self.stdout.write(
                self.style.SUCCESS(
                    f"{user.email}: administration account{' with all permissions' if user.is_superuser else ''}"
                )
            )
            return
        if resend:
            user = get_user_model().objects.filter(email__iexact=email.strip()).first()
            if user is None:
                raise CommandError("No account with this email address.")
            if user.has_usable_password():
                raise CommandError("This account already has a password; it can use 'Forgot password'.")
            if (staff or superuser) and user.account_type != "admin":
                raise CommandError(
                    "This is no administration account, and the kind of an account never changes (ADR-0142)."
                )
            if superuser and not user.is_superuser:  # e.g. the first attempt broke off before the rights were set
                user.is_superuser = True
                user.save(update_fields=["is_superuser"])
        else:
            try:
                user = invite_user(request, email, is_staff=staff, is_superuser=superuser, send=not link)
            except InvitationError as exc:
                raise CommandError(f"{exc} If the first invitation did not arrive, use --resend or --link.") from exc
        from accounts.audit_log import write

        write(
            "added" if not resend else "changed",
            f"user:{user.pk}",
            "invited from the command line",
            actor_name="manage.py",
        )
        if link:
            self.stdout.write(f"Invitation link for {user.email} (valid one day, works once):")
            self.stdout.write(invitation_url(request, user))
        else:
            if resend:
                invitations.send_invitation(request, user)
            self.stdout.write(self.style.SUCCESS(f"Invitation sent to {user.email}"))

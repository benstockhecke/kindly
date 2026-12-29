from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class AccountsConfig(AppConfig):
    name = "accounts"
    verbose_name = _("Users and security")

    def ready(self) -> None:
        from django.db.models.signals import post_migrate

        from . import audit, audit_log, sessions, signals  # noqa: F401  (connects signal handlers)
        from .roles import ensure_predefined_roles

        # After the permissions exist (Django creates them in post_migrate too).
        post_migrate.connect(ensure_predefined_roles, sender=self, dispatch_uid="kindly-predefined-roles")
        # ADR-0151: which release runs since when; roles given until a day end with it.
        from core.contributions import every_few_minutes

        from .system import expire_roles, note_release

        post_migrate.connect(note_release, sender=self, dispatch_uid="kindly-release")
        every_few_minutes.add("accounts.role_expiry", expire_roles)
        # The Pwned Passwords check answers within seconds: a thread of the worker (ADR-0099).
        from core.jobs import services

        from .pwned import serve_forever

        services.add("pwned", serve_forever)
        # The data export, built by the worker (DA-01, ADR-0113).
        from core.jobs import SOON, Kind, register

        from . import exporting

        register(
            Kind(
                "accounts.export",
                SOON,
                exporting.due,
                lambda ref, subject_id: exporting.build(int(ref), subject_id),
                seconds=30 * 60,
            )
        )

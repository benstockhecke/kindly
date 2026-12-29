from pathlib import Path

from django.apps import AppConfig
from django.db import connections
from django.db.models.signals import post_migrate

# One file per database (ADR-0008); the key is the Django database alias.
GRANTS = {
    "default": Path(__file__).with_name("grants_accounts.sql"),
    "data": Path(__file__).with_name("grants_data.sql"),
}


def apply_grants(sender, using, **kwargs) -> None:
    """Grant the web and worker roles their privileges after every migrate.

    Runs for each database ("migrate" and "migrate --database data") and for
    every freshly created test database alike; the SQL is idempotent.
    """
    with connections[using].cursor() as cursor:
        cursor.execute(GRANTS[using].read_text())


def _profile_export(person) -> dict:
    from .models import ProfileSettings

    found = (
        ProfileSettings.objects.filter(subject_id=person.subject_id)
        .values("time_zone", "modules", "packages", "womens_health", "body_formula", "birth_year")
        .first()
        or {}
    )
    return (
        {
            **found,
            "year_of_birth": found.pop("birth_year", None),
            "equations_for_body_fat": found.pop("body_formula", ""),
        }
        if found
        else {}
    )


class CoreConfig(AppConfig):
    name = "core"
    verbose_name = "kindly core"

    def ready(self) -> None:
        post_migrate.connect(apply_grants, sender=self, dispatch_uid="core.apply_grants")
        # The product's name as a setting (Zielgruppen Z0.3): put into every translated text.
        from .brand import install

        install()
        # The profile settings under the pseudonym are part of the export (ADR-0113).
        from .contributions import export

        export.add("profile_settings", _profile_export, order=35)
        # Old plain text is sealed by the worker, person by person (DA-14, ADR-0116).
        from .jobs import BACKGROUND, Kind, register
        from .sealed import seal_subject

        register(Kind("core.seal", BACKGROUND, lambda: [], lambda ref, subject_id: seal_subject(subject_id)))
        # The weekly sums of use (Zielgruppen Z0.2, ADR-0122): one job per pseudonym, queued by housekeeping.
        from .usage import KIND as USAGE
        from .usage import count_subject

        register(Kind(USAGE, 1, lambda: [], count_subject, seconds=60))

from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class SourcesConfig(AppConfig):
    name = "sources"
    verbose_name = _("Data sources")

    def ready(self) -> None:
        from . import export, jobs

        export.register()  # its sections of the data export (ADR-0098)
        jobs.register_kinds()  # its work for the worker (ADR-0099)
        # the weekly sums of use (ADR-0122): whether the person has a data source
        from core.usage import facts

        from .models import SourceConnection

        facts.add("sources.connection", ("source", lambda s: SourceConnection.objects.filter(subject_id=s).exists()))
        from core.usage import connected_sources

        connected_sources.provide(
            lambda s: [
                (source, status == SourceConnection.Status.NEEDS_ATTENTION)
                for source, status in SourceConnection.objects.filter(subject_id=s).values_list("source", "status")
            ]
        )
        from core.contributions import sealers

        from .housekeeping import hash_old_accounts

        sealers.add("source_accounts", hash_old_accounts)  # account ids as keyed hashes (DA-24, ADR-0116)

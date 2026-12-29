from django.apps import AppConfig


class MedsConfig(AppConfig):
    name = "meds"
    verbose_name = "Medication"

    def ready(self) -> None:
        from django.urls import reverse
        from django.utils.translation import gettext_lazy as _

        from core.contributions import circumstances, folder_tiles
        from reminders.kinds import Kind, register

        from . import (
            analysis_events,
            blocks,
            export,
            jobs,
            journal,
            kinds,
            mappers,  # noqa: F401  (the intake in the common model, ADR-0117)
        )
        from .service import circumstances as now

        circumstances.add("meds", now)  # a medication that slows the pulse (ADR-0179)
        blocks.register()  # its modules (ADR-0098)
        analysis_events.register()  # its starts and ends for the before/after comparison (ADR-0165)
        export.register()  # its sections of the data export
        journal.register()  # its rows in "My entries"
        jobs.register_kinds()  # its work for the worker (ADR-0099)
        register(
            Kind(
                "medication",
                _("Medication"),
                kinds.title,
                lambda r: reverse("meds:index"),
                kinds.done,
                on_done=kinds.on_done,
            )
        )
        folder_tiles.add("medications", kinds.tile, order=20)
        from core.contributions import every_few_minutes

        from .assumed import enter_passed

        every_few_minutes.add("meds.assumed", enter_passed)  # taken unless the person says otherwise (2026-12-15)

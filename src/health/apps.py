from django.apps import AppConfig
from django.db.models.signals import post_migrate


class HealthConfig(AppConfig):
    name = "health"
    verbose_name = "Health data"

    def ready(self) -> None:
        from core import contributions
        from sources import registry

        from . import (
            blocks,
            export,
            mappers,  # noqa: F401  (registers the mappers)
        )
        from .catalog import sync_catalog
        from .manual import ManualSource
        from .mapping import MAPPERS
        from .service import after_import, latest_values

        blocks.register()  # its modules (ADR-0098)
        export.register()  # its sections of the data export
        registry.register(ManualSource())
        # What sources and the analysis need from the common model (ADR-0098).
        contributions.translate_import.provide(after_import)
        contributions.is_mapped.provide(lambda source, data_type: (source, data_type) in MAPPERS)
        contributions.latest_values.provide(latest_values)
        # Recomputing the model is the worker's job, queued by "remap" (DA-04, ADR-0113).
        from core.jobs import Kind, register

        from .service import REMAP_PRIORITY, remap_one

        register(
            Kind(
                "health.remap",
                REMAP_PRIORITY,
                lambda: [],
                lambda ref, subject_id: remap_one(subject_id),
                seconds=60 * 60,
            )
        )
        # The catalogue first, then sharing's area table (it reads the adapters).
        post_migrate.connect(sync_catalog, sender=self, dispatch_uid="kindly-catalog")

from django.apps import AppConfig


class WomenConfig(AppConfig):
    name = "women"
    verbose_name = "Women's health"

    def ready(self) -> None:
        from . import (
            blocks,
            export,
            mappers,  # noqa: F401  (registers the mapper)
        )

        blocks.register()  # its modules (ADR-0098)
        export.register()  # its sections of the data export
        from core.contributions import circumstances

        from .service import circumstances as now

        circumstances.add("women", now)

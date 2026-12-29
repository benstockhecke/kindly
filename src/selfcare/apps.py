from django.apps import AppConfig


class SelfcareConfig(AppConfig):
    name = "selfcare"
    verbose_name = "Self-care in midlife"

    def ready(self) -> None:
        from . import (
            blocks,
            mappers,  # noqa: F401  (registers the mappers)
        )

        blocks.register()  # its modules (ADR-0098)

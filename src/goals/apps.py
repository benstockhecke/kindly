from django.apps import AppConfig


class GoalsConfig(AppConfig):
    name = "goals"
    verbose_name = "Goals and self-experiments"

    def ready(self) -> None:
        from core.contributions import today_lines

        from . import blocks, export
        from .views import today_lines as lines

        blocks.register()  # its modules (ADR-0098)
        export.register()  # its sections of the data export
        today_lines.add("goals", lines, order=20)

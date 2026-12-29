from django.apps import AppConfig


class RemindersConfig(AppConfig):
    name = "reminders"
    verbose_name = "Reminders"

    def ready(self):
        from core import contributions
        from core.modules import modules_changed

        from .kinds import follow_modules, register_own
        from .service import today_lines

        register_own()
        modules_changed.add("reminders", follow_modules)

        contributions.today_lines.add("reminders", today_lines, order=10)
        from . import export

        export.register()  # its section of the data export (ADR-0098)

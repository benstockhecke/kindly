from django.apps import AppConfig


class HomeConfig(AppConfig):
    name = "home"
    verbose_name = "Start page"

    def ready(self) -> None:
        from . import export, folder

        folder.register()

        export.register()  # its sections of the data export (ADR-0098)

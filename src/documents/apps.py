from django.apps import AppConfig


class DocumentsConfig(AppConfig):
    name = "documents"
    verbose_name = "Documents"

    def ready(self) -> None:
        from . import export, jobs

        export.register()  # its sections of the data export (ADR-0098)
        jobs.register_kinds()  # its work for the worker (ADR-0099)

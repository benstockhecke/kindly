from django.apps import AppConfig


class ContactsConfig(AppConfig):
    name = "contacts"
    verbose_name = "Address book"

    def ready(self) -> None:
        from . import export

        export.register()  # its section of the data export (ADR-0098)

from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class FeedbackConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "feedback"
    verbose_name = _("Reports from the beta")

    def ready(self) -> None:
        from . import export

        export.register()  # its section of the data export (ADR-0098)

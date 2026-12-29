from django.apps import AppConfig


class ShiftsConfig(AppConfig):
    """Shift work (Zielgruppen Z9, ADR-0131): the kind of shift per day as context for sleep and the analyses."""

    name = "shifts"
    verbose_name = "Shifts"

    def ready(self) -> None:
        from django.utils.translation import gettext_lazy as _

        from health.manual import ManualSource
        from sources.adapters import Capabilities, DataType

        from . import blocks, mappers  # noqa: F401  (mappers registers itself)

        blocks.register()
        from core.contributions import circumstances

        from .service import circumstances as now

        circumstances.add("shifts", now)
        ManualSource.add_data_types(
            {
                mappers.DATA_TYPE: DataType(
                    mappers.DATA_TYPE, _("Shift plan"), Capabilities(manual_import=True), domains=("stress",)
                ),
            }
        )

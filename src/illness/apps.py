from django.apps import AppConfig


class IllnessConfig(AppConfig):
    """Acute illness (ADR-0164): symptoms in groups, temperature, phases of being ill."""

    name = "illness"
    verbose_name = "Illness"

    def ready(self) -> None:
        from django.utils.translation import gettext_lazy as _

        from health.manual import ManualSource
        from sources.adapters import Capabilities, DataType

        from . import blocks, mappers  # noqa: F401  (mappers registers itself)

        blocks.register()
        from core.contributions import circumstances

        from .service import circumstances as now

        circumstances.add("illness", now)
        ManualSource.add_data_types(
            {
                mappers.DAY_TYPE: DataType(
                    mappers.DAY_TYPE,
                    _("Acute complaints: symptoms"),
                    Capabilities(manual_import=True),
                    domains=("body",),
                ),
                mappers.PHASE_TYPE: DataType(
                    mappers.PHASE_TYPE,
                    _("Acute complaints: phases"),
                    Capabilities(manual_import=True),
                    domains=("body",),
                ),
            }
        )

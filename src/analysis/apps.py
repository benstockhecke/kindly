from django.apps import AppConfig


class AnalysisConfig(AppConfig):
    name = "analysis"
    verbose_name = "Analysis"

    def ready(self) -> None:
        from core.contributions import normal_ranges
        from core.signals import data_changed

        from . import blocks, export, features, jobs, recipes  # noqa: F401  (register features and recipes)
        from .schedule import follow, normal_latest

        blocks.register()  # its modules (ADR-0098)
        export.register()  # its sections of the data export
        jobs.register_kinds()  # its work for the worker (ADR-0099)
        data_changed.connect(follow, dispatch_uid="kindly-analysis-follows-data")  # new data: analyse again
        normal_ranges.provide(normal_latest)
        from django.db.models.signals import post_migrate

        post_migrate.connect(_load_evidence, sender=self, dispatch_uid="kindly-analysis-evidence")


def _load_evidence(sender, using, **kwargs) -> None:
    """The connections backed by studies, from analysis/evidence.json (ADR-0156)."""
    if using != "data":
        return
    from .evidence import load

    load(using)

from django.apps import AppConfig


class NutritionConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "nutrition"

    def ready(self) -> None:
        from core.contributions import meal_nutrients

        from . import blocks
        from .estimate import day, rows

        def nutrients(subject_id, chosen, meals):
            found = day(subject_id, chosen, meals)
            return found, rows(found["totals"]) if found else []

        blocks.register()  # its module (ADR-0098)
        meal_nutrients.provide(nutrients)

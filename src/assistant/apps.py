from django.apps import AppConfig


class AssistantConfig(AppConfig):
    name = "assistant"
    verbose_name = "Assistant"

    def ready(self) -> None:
        from core.contributions import ai_completion

        from . import export
        from .service import completion_for

        export.register()  # its sections of the data export (ADR-0098)
        ai_completion.provide(completion_for)  # the food matching uses the person's AI

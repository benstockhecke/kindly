from django.apps import AppConfig


class PublicConfig(AppConfig):
    name = "public"
    verbose_name = "public pages"
    default_auto_field = "django.db.models.BigAutoField"

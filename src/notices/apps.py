from django.apps import AppConfig


class NoticesConfig(AppConfig):
    """Announcements of the administration and the maintenance mode (ADR-0146)."""

    name = "notices"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from core.contributions import admin_attention

        admin_attention.add("notices.maintenance", maintenance_on)


def maintenance_on(user) -> list:
    """The maintenance mode is on: everybody else sees the maintenance page (ADR-0146, ADR-0152)."""
    from django.urls import reverse
    from django.utils.translation import gettext as _

    from accounts.attention import NOW, Item

    from . import maintenance

    if not maintenance.is_on():
        return []
    return [
        Item(
            NOW,
            _("The maintenance mode is on: everybody else sees the maintenance page."),
            reverse("administration:operations"),
            "operations",
        )
    ]

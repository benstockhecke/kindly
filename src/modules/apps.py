from django.apps import AppConfig


class ModulesConfig(AppConfig):
    name = "modules"
    verbose_name = "Modules and packages"

    def ready(self) -> None:
        from django.contrib.auth import get_user_model
        from django.db.models.signals import post_save

        from . import catalogue  # noqa: F401 - provides the catalogue's states to core.modules (ADR-0143)
        from .service import follow_womens_health

        post_save.connect(follow_womens_health, sender=get_user_model(), dispatch_uid="modules-womens-health")

        from core.contributions import admin_attention

        admin_attention.add("modules.approval", waiting_for_approval)
        from core.contributions import page_title

        from .nav import title_of

        page_title.provide(title_of)
        from core.contributions import kindly_map

        from .nav import describe

        kindly_map.provide(describe)  # the assistant knows its way around (ADR-0181)


def waiting_for_approval(user) -> list:
    """Changes of building blocks and themes waiting for a second account (ADR-0143), for the administration's
    overview and menu (ADR-0152)."""
    from django.urls import reverse
    from django.utils.translation import ngettext

    from accounts.attention import SOON, Item

    from .models import BlockRequest

    n = BlockRequest.objects.filter(decision=BlockRequest.WAITING).count()
    if not n:
        return []
    return [
        Item(
            SOON,
            ngettext(
                "%(n)d change of building blocks is waiting for approval.",
                "%(n)d changes of building blocks are waiting for approval.",
                n,
            )
            % {"n": n},
            reverse("administration:blocks") + "#h-approval",
            "blocks",
            n,
        )
    ]

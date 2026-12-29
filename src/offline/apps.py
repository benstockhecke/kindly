from django.apps import AppConfig


class OfflineConfig(AppConfig):
    """Using kindly without a network (ADR-0163): the devices a person set up, and entries made without a network,
    each taken only once."""

    name = "offline"
    verbose_name = "Offline"

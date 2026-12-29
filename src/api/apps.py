from django.apps import AppConfig


class ApiConfig(AppConfig):
    """The root of kindly's API (ADR-0162): hangs the routers of the apps together; the contract's commands."""

    name = "api"

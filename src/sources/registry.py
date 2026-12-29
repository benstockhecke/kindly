"""
Registry of the installed source adapters.

Each source app registers its adapter in ``AppConfig.ready()``. The sync logic
and the pages only ever look adapters up here, so adding a source does not
touch them (acceptance criterion 5).
"""

from .adapters import Adapter

_adapters: dict[str, Adapter] = {}


class UnknownSource(KeyError):
    pass


def register(adapter: Adapter) -> None:
    existing = _adapters.get(adapter.source)
    if existing is not None and type(existing) is not type(adapter):
        raise ValueError(f"source {adapter.source!r} is already registered")
    _adapters[adapter.source] = adapter


def unregister(source: str) -> None:
    _adapters.pop(source, None)


def get(source: str) -> Adapter:
    """The adapter, if this server can offer it: one whose client id is missing is unknown (ADR-0175)."""
    found = _adapters.get(source)
    if found is None or not found.configured():
        raise UnknownSource(source)
    return found


def all_adapters() -> list[Adapter]:
    return sorted((a for a in _adapters.values() if a.configured()), key=lambda a: a.label.lower())

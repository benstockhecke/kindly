"""
Source modules (ADR-0030): what a source brings along, in one package
``sources/<source>/``, and how it is plugged in.

A source module consists of

* ``apps.py``: a ``SourceModule`` naming the adapter class;
* the adapter (``adapter.py`` or ``source.py``): how to connect and fetch,
  with its data types, each described in plain words for the person
  (``DataType.description``) and, if it needs another data type of the same
  source, saying so (``DataType.requires``);
* ``mappers.py`` (optional): what the raw records mean in the common model
  (health.mapping). A data type without a mapper is stored but not yet
  evaluated, and the sources page says so.

The common catalogue of values (health/catalog.py) stays shared: sleep
duration is one value whatever source delivers it. Analyses never ask for
a module, only for values (ADR-0030).

tests/test_modules.py checks every installed module against this.
"""

from __future__ import annotations

from importlib import import_module

from django.apps import AppConfig


class SourceModule(AppConfig):
    """Registers the module's adapter and its mappers when Django starts."""

    adapter_class = ""  # "adapter.GarminAdapter": module within the package, class
    default = False  # never picked by Django itself; each module's own config says default = True

    def ready(self) -> None:
        from . import registry

        module, cls = self.adapter_class.rsplit(".", 1)
        registry.register(getattr(import_module(f"{self.name}.{module}"), cls)())
        try:
            import_module(f"{self.name}.mappers")  # registers the mappers
        except ModuleNotFoundError as error:
            if error.name != f"{self.name}.mappers":
                raise


# Writing into a calendar (ADR-0140) is the same service as reading it: the same logo.
SAME_LOGO = {"gcal_write": "gcal", "outlook_write": "outlook"}


def logo(source: str) -> str | None:
    """The module's logo (ADR-0031, ADR-0032): ``static/sources/logos/<source>``
    (.svg or .png; where each comes from: QUELLEN.md there). None: the tile
    shows the initials."""
    from django.contrib.staticfiles import finders
    from django.templatetags.static import static

    source = SAME_LOGO.get(source, source)
    for ending in ("svg", "png"):
        path = f"sources/logos/{source}.{ending}"
        if finders.find(path):
            return static(path)
    return None


# Sources without a logo of their own get a neutral symbol, not two letters that look like a loading error (DR-10)
SOURCE_ICONS = {"weather": "sun", "kachelmann": "sun", "demo": "flask-conical"}


def icon(source: str) -> str:
    return SOURCE_ICONS.get(source, "plug")


def initials(label: str) -> str:
    """Two letters for the tile without a logo: "Garmin" -> "Ga"."""
    first = str(label).split()[0] if str(label).split() else "?"
    return first[:2]


def mapped(source: str, data_type: str) -> bool:
    """Whether kindly evaluates this data type (has a mapper for it)."""
    from core import contributions

    return contributions.is_mapped(source, data_type)

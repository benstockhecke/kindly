"""
Areas of life (ADR-0007, section 6; ADR-0014): what a person can share.

Every data type of every source names its areas (``DataType.domains``). A
share grants reading the data of the chosen areas. The roles are only
templates: they suggest areas, the person always chooses.
"""

from django.utils.translation import gettext_lazy as _

from health.domains import DOMAINS, SHORT  # noqa: F401 - the areas themselves (ADR-0098)

from .roles import MESSAGE_FREE, PRIVATE_LINK_DAYS, PRIVATE_ROLES, PROFESSIONAL_ROLES, RELATIONS, RELATIVE_ROLES  # noqa: F401

# What else a share may show besides the areas (ADR-0033); each can be
# switched on or off.
ITEMS = {
    "values": _("Current values"),
    "history": _("Courses over time"),
    "normal": _("Normal ranges (HRV, resting heart rate, sleep, AHI)"),
    "table": _("Daily table of the last two weeks"),
    "sources": _("Sources and devices"),
    "export": _("Download as a table (CSV)"),
}

# What the other side may do besides reading (ADR-0046); stored in
# ``Share.items`` (only the sharing person changes it), accounts only.
PERMISSIONS = {
    "suggest_plan": _("May suggest calendar entries and tasks for my plan (I decide what I take)"),
    # ADR-0057: a personal account (a relative) acts for the person in kindly.
    "proxy": _("May act for me (power of attorney): see everything and enter for me"),
}

# Kind of relation: (name, suggested areas, suggested items), from the register of the roles (ADR-0157, E2): the
# relations are the professions. Only templates: the person always chooses (ADR-0014, ADR-0033).

ROLES = {k: (r.name, list(r.areas), list(r.items)) for k, r in RELATIONS.items()}
# Along these shares the two sides can write to each other (ADR-0149); not with a caring relative (ADR-0153).
MESSAGE_ROLES = PROFESSIONAL_ROLES - MESSAGE_FREE

# Version of the consent text the person confirms when sharing (stored with
# each share). Change it when the text changes.
CONSENT_VERSION = "share-consent/1"


def every_adapter_class() -> list:
    """The adapter classes of all source modules in the code, switched on or not (FUI-04): which area a data type
    belongs to does not depend on whether its module is on; whether it is on, other places decide. Otherwise a
    process with other switches than the web process (``migrate``) would write a table without, say, glucose."""
    from importlib import import_module
    from pathlib import Path

    import sources
    from sources.modules import SourceModule

    found = []
    for apps in sorted(Path(sources.__file__).parent.glob("*/apps.py")):
        package = f"sources.{apps.parent.name}"
        for value in vars(import_module(f"{package}.apps")).values():
            if (
                isinstance(value, type)
                and issubclass(value, SourceModule)
                and value is not SourceModule
                and value.adapter_class
            ):
                module, cls = value.adapter_class.rsplit(".", 1)
                found.append(getattr(import_module(f"{package}.{module}"), cls))
    return found


def sync_data_type_domains(using="data", **kwargs) -> None:
    """post_migrate: which (source, data type) belongs to which area, from the
    adapters of all source modules (installed or not, FUI-04) and the registered ones;
    the database's sharing policy reads this table."""
    if using != "data":
        return
    from django.db import transaction

    from sources import registry

    from .models import DataTypeDomain

    adapters = [*every_adapter_class(), *registry.all_adapters()]
    rows = {
        (adapter.source, data_type.name, domain)
        for adapter in adapters
        for data_type in adapter.data_types.values()
        for domain in data_type.domains
    }
    with transaction.atomic(using="data"):
        DataTypeDomain.objects.all().delete()
        DataTypeDomain.objects.bulk_create(
            [DataTypeDomain(source=s, data_type=t, domain=d) for s, t, d in sorted(rows)]
        )

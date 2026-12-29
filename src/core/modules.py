"""
Modules and packages (ADR-0058, ADR-0098): the building blocks a person
switches on and off, and the packages that combine them.

The list lives here, at the bottom of the layers, so that every app can ask
whether a module is on. Each app registers its own modules in
``AppConfig.ready()`` (``<app>/blocks.py``); the app ``modules`` registers the
packages, their groups and the areas, and offers the pages to choose.
"""

from __future__ import annotations

from dataclasses import dataclass

from .contributions import Contributions, Provider


@dataclass(frozen=True)
class Area:
    key: str
    name: object
    icon: str


ANY = "*"


@dataclass(frozen=True)
class Module:
    key: str
    name: object
    description: object
    area: str
    icon: str
    namespaces: tuple = ()  # URL namespaces that belong to it alone
    url_names: tuple = ()  # "namespace:name" that belong to it
    requires: tuple = ()
    advanced: bool = False  # offered in the detailed view
    # ADR-0082: the areas of data (DataType.domains of the sources) it shows;
    # ANY: it works with whatever the sources bring (goals, analyses).
    data: tuple = ()
    # The values (codes without "obs:") its pages show from data sources, when they are only a few: then it counts as
    # filled by a source only if that source delivered one of them (request, 2026-12-12: "Akute Beschwerden" was listed
    # under "with your data sources" for the temperature, which none of the connected sources delivers)
    shows: tuple = ()
    # The areas a source must bring for the module to count as filled by the person's sources ("Mit deinen
    # Datenquellen"); None: those of ``data``. Empty: never, its pages live on what the person enters (a diary), the
    # sources only add context (glucose was listed although no source delivered it).
    fed_by: tuple | None = None
    # Place in the list of all modules; each app registers its own (ADR-0098).
    order: int = 0
    # What it is for, in one line, when the description does not say it plainly (docs/zweckbestimmung.md,
    # ADR-0106); tests/test_legal_wording.py checks it with the name and the description.
    purpose: object = ""
    # The contract (ADR-0143, docs/bausteine.md): its version (raised when what it does changes noticeably) and
    # whether it is code of this project or a definition file (src/definitions).
    version: int = 1
    source: str = "code"
    # Medical building blocks (ADR-0144): "no", "candidate" (built, not certified: only where the server allows
    # uncertified ones, KINDLY_UNCERTIFIED_MEDICAL) or "certified" (``certificate``: class, notified body, version).
    medical: str = "no"
    certificate: str = ""
    # What a theme may set for this block (ADR-0144): names of its presets, e.g. ("questions",).
    presets: tuple = ()


@dataclass(frozen=True)
class Package:
    key: str
    name: object
    description: object
    icon: str
    modules: tuple
    for_whom: object = ""
    group: str = ""  # the area of life on the packages page (ADR-0068)
    version: int = 1  # ADR-0143, as for Module
    source: str = "code"
    medical: str = "no"  # ADR-0144, as for Module
    certificate: str = ""
    # Its settings of shared blocks (ADR-0144): ((block, preset, (values, ...)), ...).
    presets: tuple = ()


@dataclass(frozen=True)
class Group:
    key: str
    name: object
    icon: str


MODULES: dict[str, Module] = {}
PACKAGES: dict[str, Package] = {}
GROUPS: dict[str, Group] = {}
AREAS: dict[str, Area] = {}


def add_modules(*modules: Module) -> None:
    """Register modules; the list stays in ``order`` (the same object, so imports keep seeing it)."""
    ordered = sorted(
        [*(m for m in MODULES.values() if m.key not in {n.key for n in modules}), *modules], key=lambda m: m.order
    )
    MODULES.clear()
    MODULES.update((m.key, m) for m in ordered)


# Modules behind a medical part (Zielgruppen Z10, ADR-0145): key -> key of the part in core.medical (whose server
# switch is the upper limit, e.g. "glucose" -> KINDLY_GLUCOSE).
MODULE_SWITCHES: dict[str, str] = {}
# Modules that may only be switched on under a condition (Zielgruppen Z10: recovery only together with a
# counselling service): key -> function (user) -> bool, registered by the app that owns the module.
MODULE_CONDITIONS: dict = {}


# --- The administration's catalogue (ADR-0143) ---------------------------------------------------------------
# Every building block and theme is installed or not, and an installed one is active, inactive or withdrawn:
#   active     offered and working;
#   withdrawn  working for whoever has it, offered to nobody new;
#   inactive   off for everybody (pages, widgets, reminders hidden; the data stays);
#   not installed (None)  shipped with the release but not taken into the offer yet.
# The modules app keeps the states (accounts database) and provides them here; without it everything shipped is
# active. ``kind`` is "module" or "theme".
ACTIVE, WITHDRAWN, INACTIVE = "active", "withdrawn", "inactive"
catalogue = Provider("the administration's catalogue: {(kind, key): state}", default=lambda: None)
# Given to groups only, for a trial (ADR-0146): {(kind, key): (group id, ...)}; members get it as its state says,
# for everybody else it is off as if not installed. Questions without a person (visitors, "for everybody") see it off.
audience = Provider("building blocks and themes for groups only: {(kind, key): groups}", default=dict)


def _states(user=None) -> dict | None:
    """The catalogue's states as they hold for this person (or, without one, for everybody)."""
    states = catalogue()
    limited = audience()
    if states is None or not limited:
        return states
    from . import medical

    mine = medical.groups_of(getattr(user, "subject_id", None)) if user is not None else set()
    return {k: (s if k not in limited or set(limited[k]) & mine else None) for k, s in states.items()}


def state(kind: str, key: str, user=None) -> str | None:
    states = _states(user)
    return ACTIVE if states is None else states.get((kind, key))


def for_groups_only(kind: str, key: str) -> tuple | None:
    """The groups a block or theme is given to for a trial, or None (for everybody)."""
    return audience().get((kind, key))


def catalogue_off(kind: str = "module", user=None) -> set[str]:
    """Off by the catalogue (not installed, inactive, or given to groups this person is not in, ADR-0146) or as a
    medical part that is off (ADR-0144, ADR-0145), with the themes that bring one."""
    keys = MODULES if kind == "module" else PACKAGES
    states = _states(user)
    if states is None:
        return medical_off(kind)
    return {k for k in keys if states.get((kind, k)) not in (ACTIVE, WITHDRAWN)} | medical_off(kind)


def _part_of(key: str) -> str | None:
    """The medical part a building block belongs to (core.medical), or None."""
    if key in MODULE_SWITCHES:
        return MODULE_SWITCHES[key]
    module = MODULES.get(key)
    return f"block:{key}" if module is not None and module.medical != "no" else None


def medical_off(kind: str = "module", user=None) -> set[str]:
    """Building blocks (or themes) off as medical parts (ADR-0145): for everybody, or with ``user`` for this
    person (a part given to groups only); a theme with such a block, or behind such a part itself."""
    from . import medical

    subject_id = getattr(user, "subject_id", None)

    def off(part):
        return not (medical.allowed(part, subject_id) if user is not None else medical.is_on(part))

    blocks = {k for k in MODULES if (part := _part_of(k)) and off(part)}
    if kind == "module":
        return blocks
    uncertified = not medical.switch("KINDLY_UNCERTIFIED_MEDICAL")
    return {
        k
        for k, p in PACKAGES.items()
        if set(p.modules) & blocks
        or (k in PACKAGE_SWITCHES and off(PACKAGE_SWITCHES[k]))
        or (p.medical == "candidate" and uncertified)
    }


def presets_for(packages, block: str, preset: str) -> set | None:
    """What the person's themes set for a shared block (ADR-0144): the union over the chosen themes that bring it.
    None: no chosen theme brings it, or one brings it without setting this; then the block works in full."""
    bringing = [PACKAGES[p] for p in packages or () if p in PACKAGES and block in PACKAGES[p].modules]
    if not bringing:
        return None
    found = set()
    for package in bringing:
        values = [v for b, name, v in package.presets if b == block and name == preset]
        if not values:
            return None
        found |= set(values[0])
    return found


def not_offered(kind: str = "module", user=None) -> set[str]:
    """Offered to nobody new (also the withdrawn ones), or not to this person (a trial of other groups)."""
    keys = MODULES if kind == "module" else PACKAGES
    states = _states(user)
    if states is None:
        return set()
    return {k for k in keys if states.get((kind, k)) != ACTIVE}


def switched_off(user=None) -> set[str]:
    """Modules not offered, whatever a person chose: a medical part that is off (ADR-0106, ADR-0145; with ``user``
    also one not given to this person) or the catalogue holds back (ADR-0143)."""
    from . import medical

    early = medical.allowed("early_hints", user.subject_id) if user is not None else medical.is_on("early_hints")
    return (set() if early else {"early"}) | _off_for_all(user)


def _off_for_all(user=None) -> set[str]:
    """What is off whatever was chosen: the catalogue (not installed, inactive) or a medical part that is off (with
    ``user``: not given to this person)."""
    return catalogue_off("module", user) | medical_off("module", user)


def allowed_for(user, keys) -> set[str]:
    """The modules of ``keys`` this person may switch on now: none the operator switched off or withdrew, none of a
    medical part not given to this person, and those with a condition only when it holds."""
    off = _off_for_all(user) | not_offered("module", user)
    return {k for k in keys if k not in off and (k not in MODULE_CONDITIONS or MODULE_CONDITIONS[k](user))}


# Whole topics behind a medical part (Zielgruppen Z10, Z11, ADR-0145): key -> key of the part.
PACKAGE_SWITCHES: dict[str, str] = {}


def packages_switched_off(user=None) -> set[str]:
    """Packages not offered and not started by a link: behind a medical part that is off (with ``user``: not given
    to this person; without: not given to everybody), held back by the catalogue (ADR-0143), or bringing a
    building block that is not offered."""
    from . import medical

    held = not_offered("module", user)
    if user is None:
        closed = {k for k, part in PACKAGE_SWITCHES.items() if not medical.for_everybody(part)}
        closed |= {
            k
            for k, p in PACKAGES.items()
            if any((part := _part_of(m)) and not medical.for_everybody(part) for m in p.modules)
        }
    else:
        closed = medical_off("theme", user)
    return (
        closed
        | not_offered("theme", user)
        | medical_off("theme")
        | {k for k, p in PACKAGES.items() if set(p.modules) & held}
    )


START_TOPIC = "kindly_start_topic"  # session: the topic a person came for (/start/<topic>/, Zielgruppen Z0.1)


def offered_packages(user=None) -> dict:
    """The packages a person can choose: without those the operator switched off (ADR-0106) or not given to this
    person (ADR-0145)."""
    off = packages_switched_off(user)
    return {k: p for k, p in PACKAGES.items() if k not in off}


def add(target: dict, *items) -> None:
    for item in items:
        target[item.key] = item


# Areas of sharing and the modules that feed them: an area is paused in the
# person's shares when all of them are off (ADR-0058).
SHARE_AREAS = {
    "mind": ("diary", "skills", "activities", "questionnaires", "stress", "mindfulness"),
    "mind_urges": ("skills", "questionnaires"),
    "women": ("cycle", "fertility", "pregnancy", "postpartum", "menopause"),
    "men": ("men", "sexuality"),
    "medication": ("meds",),
    "lab": ("lab",),
    "sleep": ("sleep", "cpap", "sleepcare"),
    "breathing": ("cpap",),
    "training": ("training",),
    "nutrition": ("nutrition",),
    "habits": ("habits",),
    "consumption": ("alcohol", "smokefree", "recovery"),
    "glucose": ("glucose",),
}
DEFAULT = ("diary", "visit", "emergency", "analysis")  # a new person before choosing (package "getting started");
# analyses for every new person (request, 2026-12-12, on in the detailed view

# Callbacks (subject_id, set of modules on), called in the person's context
# after the modules changed: mind sets the diary topics, reminders pauses
# reminders of modules switched off, sharing pauses areas (ADR-0058).
modules_changed = Contributions("follow a change of the person's modules")


def closure(keys) -> list[str]:
    """The modules with what they need."""
    found = set(k for k in keys if k in MODULES)
    changed = True
    while changed:
        changed = False
        for key in list(found):
            for need in MODULES[key].requires:
                if need not in found:
                    found.add(need)
                    changed = True
    return [k for k in MODULES if k in found]


def owners(namespace: str, url_name: str) -> list[str]:
    """The modules a page belongs to (any of them on opens it); core pages:
    none. A page named by itself wins over its namespace."""
    full = f"{namespace}:{url_name}" if namespace else url_name
    named = [m.key for m in MODULES.values() if full in m.url_names]
    if named:
        return named
    return [m.key for m in MODULES.values() if namespace and namespace in m.namespaces]


def active(user) -> set[str]:
    if user is None or not user.is_authenticated or getattr(user, "accompanies", False):
        return set()
    on = set(user.modules if user.modules_chosen else DEFAULT)
    return on - _off_for_all(user)  # a switch off holds whatever was chosen


def is_on(user, key: str) -> bool:
    return key in active(user)


def packages_on(user) -> set[str]:
    """The packages the person switched on (ADR-0070); a new account has the
    starting package."""
    if user is None or not user.is_authenticated or getattr(user, "accompanies", False):
        return set()
    return (set(user.packages or []) if user.modules_chosen else {"start"}) - catalogue_off("theme", user)


def paused_areas(modules: set[str]) -> set[str]:
    return {area for area, feeding in SHARE_AREAS.items() if not any(m in modules for m in feeding)}

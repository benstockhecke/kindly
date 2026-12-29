"""
The administration's catalogue of building blocks and themes (ADR-0143): what is installed, and the changes.

States live in ``core.BlockState`` (data database, read by web and worker); this module provides them to
``core.modules.catalogue`` with a short cache, checks every change against the rules below and, when the
approval is switched on, holds it as a ``BlockRequest`` until a second account decides.

Rules (the contract's "Lebenszyklus", docs/bausteine.md):

* install: shipped with the release and not installed; what it needs (a building block's requirements, a theme's
  building blocks) is installed and activated in the same change (``plan``).
* activate: installed and not active; what it needs is activated with it.
* a medical building block not certified yet (``medical="candidate"``) is installed or activated only where the
  server allows uncertified medical blocks (KINDLY_UNCERTIFIED_MEDICAL: development and staging).
* withdraw: active; no active building block requires it.
* deactivate: not inactive; no building block that is still working requires it.
* uninstall ("delete"): withdrawn or inactive, nobody uses it, nothing installed requires or contains it. The
  data of the people who used it earlier stays theirs: it is deleted with their account or by themselves.
  ``uninstall_with_blocks`` (themes): also the building blocks no other installed theme or block needs; those
  people still use stay.
* update: installed with an older version of the contract than the one shipped.
"""

from __future__ import annotations

import time

from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.utils import timezone

from core.modules import ACTIVE, DEFAULT, INACTIVE, MODULES, PACKAGES, WITHDRAWN, audience, catalogue, closure

TTL = 5.0  # seconds; a change in another process shows after at most this long
_cache: dict = {"at": 0.0, "states": None, "audience": None}
ACTIONS = (
    "install",
    "activate",
    "update",
    "withdraw",
    "deactivate",
    "uninstall",
    "uninstall_with_blocks",
)  # mild to final
WORKING = (ACTIVE, WITHDRAWN)


class Refused(Exception):
    """A change the rules do not allow; the message says why (shown to the admin)."""


def invalidate() -> None:
    _cache["at"], _cache["states"], _cache["audience"] = 0.0, None, None


def _load() -> None:
    now = time.monotonic()
    if _cache["states"] is None or _cache["audience"] is None or now - _cache["at"] > TTL:
        from core.models import BlockAudience, BlockState

        _cache["states"] = {(s.kind, s.key): s.state for s in BlockState.objects.all()}
        _cache["audience"] = {(a.kind, a.key): tuple(a.groups or ()) for a in BlockAudience.objects.all()}
        _cache["at"] = now


@catalogue.provide
def states() -> dict:
    _load()
    return _cache["states"]


@audience.provide
def audiences() -> dict:
    """{(kind, key): groups} of the blocks and themes given to groups only (ADR-0146)."""
    _load()
    return _cache["audience"]


def set_audience(kind: str, key: str, groups, user) -> list[tuple[str, str]]:
    """Give a block or theme to these groups only (a trial), or with ``groups`` None to everybody again. A theme
    takes its own building blocks along (those no other theme brings), so that a new theme is tried as a whole.
    Returns what changed, (kind, key) each; in the change history."""
    from django.contrib.admin.models import CHANGE

    from core.models import BlockAudience

    targets = [(kind, key)] + ([("module", m) for m in only_here(key)] if kind == "theme" else [])
    with transaction.atomic():
        for k, s in targets:
            if groups is None:
                BlockAudience.objects.filter(kind=k, key=s).delete()
            else:
                BlockAudience.objects.update_or_create(kind=k, key=s, defaults={"groups": sorted(set(groups))})
            _log(user, k, s, CHANGE, "for everybody" if groups is None else "for groups")
    invalidate()
    return targets


def shipped(kind: str) -> dict:
    """What this release brings: key -> Module or Package."""
    from . import registry  # noqa: F401 - registers the packages

    return dict(MODULES if kind == "module" else PACKAGES)


def requirers(key: str) -> list[str]:
    """Building blocks that require this one."""
    return [m.key for m in MODULES.values() if key in m.requires]


def containers(key: str) -> list[str]:
    """Themes that bring this building block."""
    return [p.key for p in shipped("theme").values() if key in p.modules]


def _ordered(keys) -> list[str]:
    """Building blocks with what they require first."""
    left, done = set(keys), []
    position = {k: i for i, k in enumerate(MODULES)}
    while left:
        ready = sorted((k for k in left if not set(MODULES[k].requires) & left), key=lambda k: position.get(k, 0))
        ready = ready or sorted(left)  # a circle of requirements: in the list's order
        done += ready
        left -= set(ready)
    return done


def needed(kind: str, key: str) -> list[str]:
    """The building blocks it brings, with everything they require, requirements first."""
    item = shipped(kind)[key]
    return _ordered(closure(item.requires if kind == "module" else item.modules))


def only_here(theme: str) -> list[str]:
    """The building blocks that go with a theme when it is deleted with its blocks: no other installed theme brings
    them, no other installed block needs them, not the start of every new account. Requirers first."""
    current = states()
    mine = set(needed("theme", theme))
    others = {
        m
        for t, p in shipped("theme").items()
        if t != theme and current.get(("theme", t)) is not None
        for m in closure(p.modules)
    }
    going = {m for m in mine if m not in others and m not in DEFAULT}
    changed = True
    while changed:  # a block another installed block (outside) still needs stays, and so does what it needs
        changed = False
        for m in list(going):
            if any(
                m in MODULES[o].requires for o in MODULES if o not in going and current.get(("module", o)) is not None
            ):
                going.discard(m)
                changed = True
    return list(reversed(_ordered(going)))


def plan(kind: str, key: str, action: str) -> list[tuple[str, str, str]]:
    """The steps of a change: installing or activating brings what is needed along; deleting a theme with its
    blocks takes them along (those people still use stay: checked when it is carried out)."""
    current = states()
    if action in ("install", "activate"):
        steps = []
        for m in needed(kind, key):
            if m == key and kind == "module":
                continue
            state = current.get(("module", m))
            if state is None:
                steps.append(("module", m, "install"))
            elif state != ACTIVE:
                steps.append(("module", m, "activate"))
        return steps + [(kind, key, action)]
    if action == "uninstall_with_blocks":
        steps = [(kind, key, "uninstall")]
        for m in only_here(key):
            if current.get(("module", m)) == ACTIVE:
                steps.append(("module", m, "deactivate"))
            if current.get(("module", m)) is not None:
                steps.append(("module", m, "uninstall"))
        return steps
    return [(kind, key, action)]


def medical_blocked(kind: str, key: str) -> bool:
    """A medical building block without certificate (or a theme bringing one) where the server does not allow
    them."""
    from core import medical

    if medical.switch("KINDLY_UNCERTIFIED_MEDICAL"):  # the server's upper limit (ADR-0144, ADR-0145)
        return False
    keys = [key] if kind == "module" else []
    keys += needed(kind, key)
    return any(MODULES[k].medical == "candidate" for k in keys if k in MODULES) or (
        kind == "theme" and shipped("theme")[key].medical == "candidate"
    )


def in_use(kind: str, key: str) -> bool:
    """Whether any person has it on: one answer, never a number or a name. Each person is looked at in their own
    context (Row-Level Security), as when they use kindly themselves."""
    from django.contrib.auth import get_user_model

    from core.profile import load
    from core.rls import subject_context

    people = get_user_model().objects.filter(account_type="person").values_list("subject_id", "modules_chosen")
    for subject_id, chosen in people.iterator():
        with subject_context(subject_id):
            settings = load(subject_id)
        if kind == "module":
            on = set(settings.modules or []) if chosen else set(DEFAULT)
        else:
            on = set(settings.packages or []) if chosen else {"start"}
        if key in on:
            return True
    return False


def check(kind: str, key: str, action: str, *, people: bool = True) -> None:
    """Raise Refused when the rules do not allow it now. ``people=False``: without asking whether anybody uses it
    (for showing the button; asked when it is pressed)."""
    from django.utils.translation import gettext as _

    found = shipped(kind)
    if action not in ACTIONS or key not in found:
        raise Refused(_("This building block or theme is not part of this release."))
    current = states().get((kind, key))
    item = found[key]

    def names(keys):
        return ", ".join(str(MODULES[k].name) if k in MODULES else k for k in keys)

    if action in ("install", "activate", "update") and medical_blocked(kind, key):
        raise Refused(_("A medical building block without certificate: not here (only in development and on staging)."))
    if action == "install":
        if current is not None:
            raise Refused(_("It is installed already."))
        return
    if current is None:
        raise Refused(_("It is not installed."))
    if action == "update":
        if getattr(item, "version", 1) <= _installed_version(kind, key):
            raise Refused(_("The installed version is the newest."))
        return
    if action == "activate":
        if current == ACTIVE:
            raise Refused(_("It is active already."))
        return
    dependants = [m for m in requirers(key) if states().get(("module", m)) in WORKING] if kind == "module" else []
    if action == "withdraw":
        if current != ACTIVE:
            raise Refused(_("Only an active one can be withdrawn."))
        active = [m for m in dependants if states().get(("module", m)) == ACTIVE]
        if active:
            raise Refused(_("Withdraw or deactivate first what needs it: %(names)s.") % {"names": names(active)})
        return
    if action == "deactivate":
        if current == INACTIVE:
            raise Refused(_("It is inactive already."))
        if dependants:
            raise Refused(_("Deactivate first what needs it: %(names)s.") % {"names": names(dependants)})
        return
    if action == "uninstall_with_blocks" and kind != "theme":
        raise Refused(_("Only a theme takes its building blocks along."))
    # uninstall
    if current == ACTIVE:
        raise Refused(_("Withdraw or deactivate it first."))
    if kind == "module":
        installed = [m for m in requirers(key) if states().get(("module", m)) is not None]
        if installed:
            raise Refused(_("Delete first what needs it: %(names)s.") % {"names": names(installed)})
        themes = [t for t in containers(key) if states().get(("theme", t)) is not None]
        if themes:
            raise Refused(
                _("Delete first the themes that bring it: %(names)s.")
                % {"names": ", ".join(str(PACKAGES[t].name) for t in themes)}
            )
    if people and in_use(kind, key):
        raise Refused(_("People still use it. Withdraw it and wait until nobody has it on any more."))


def _installed_version(kind: str, key: str) -> int:
    from core.models import BlockState

    return BlockState.objects.filter(kind=kind, key=key).values_list("version", flat=True).first() or 0


def _log(user, kind: str, key: str, flag: int, message: str) -> None:
    from core.models import BlockState

    LogEntry.objects.create(
        user_id=user.pk,
        content_type=ContentType.objects.get_for_model(BlockState),
        object_id="",
        object_repr=f"{kind}:{key}",
        action_flag=flag,
        change_message=message,
    )


MESSAGES = {
    "install": "installed",
    "activate": "activated",
    "deactivate": "deactivated",
    "withdraw": "withdrawn",
    "uninstall": "deleted from the catalogue",
    "update": "updated",
}


def _write(kind: str, key: str, action: str) -> None:
    from core.models import BlockState

    item = shipped(kind)[key]
    if action == "install":
        BlockState.objects.create(kind=kind, key=key, state=ACTIVE, version=getattr(item, "version", 1))
    elif action == "uninstall":
        BlockState.objects.filter(kind=kind, key=key).delete()
    elif action == "update":
        BlockState.objects.filter(kind=kind, key=key).update(
            version=getattr(item, "version", 1), changed_at=timezone.now()
        )
    else:
        new = {"activate": ACTIVE, "deactivate": INACTIVE, "withdraw": WITHDRAWN}[action]
        BlockState.objects.filter(kind=kind, key=key).update(state=new, changed_at=timezone.now())


def apply(kind: str, key: str, action: str, user) -> list[tuple[str, str, str]]:
    """Carry out a change with all its steps, all or nothing; each step is checked against the rules as it comes.
    Returns the steps carried out. Blocks a theme would take along that people still use stay."""
    from core.routers import DATABASE

    check(kind, key, action)
    done = []
    with transaction.atomic(using=DATABASE):
        for step in plan(kind, key, action):
            invalidate()  # each step sees the ones before it
            if step[0] == "module" and step[2] == "uninstall" and step[1] != key and in_use("module", step[1]):
                continue  # taken along only if nobody uses it
            if step[0] == "module" and step[2] == "deactivate" and step[1] != key and in_use("module", step[1]):
                continue
            check(*step)
            _write(*step)
            done.append(step)
    invalidate()
    for k, s_key, a in done:
        flag = ADDITION if a == "install" else DELETION if a == "uninstall" else CHANGE
        _log(user, k, s_key, flag, MESSAGES[a])
    return done


def approval_required() -> bool:
    from .models import CataloguePolicy

    return CataloguePolicy.get().approval_required


def ask(kind: str, key: str, action: str, user):
    """With the approval on: hold the change for a second account. Returns the request."""
    from .models import BlockRequest

    if action != "approval_off":
        check(kind, key, action)
    if BlockRequest.objects.filter(kind=kind, key=key, decision=BlockRequest.WAITING).exists():
        from django.utils.translation import gettext as _

        raise Refused(_("A change of it is already waiting for approval."))
    found = BlockRequest.objects.create(kind=kind, key=key, action=action, asked_by=user)
    _log(user, kind, key, CHANGE, f"asked: {MESSAGES.get(action, 'approval switched off')}")
    return found


def may_approve(user) -> bool:
    return user.is_superuser or user.has_perm("modules.approve_block")


def decide(request_obj, user, approve: bool) -> None:
    """A second account approves (the change is carried out) or rejects; the one who asked may only cancel."""
    from django.utils.translation import gettext as _

    from .models import BlockRequest, CataloguePolicy

    if request_obj.decision != BlockRequest.WAITING:
        raise Refused(_("This request has been decided already."))
    own = request_obj.asked_by_id == user.pk
    if own and approve:
        raise Refused(_("A change you asked for needs the approval of another account."))
    if not own and not may_approve(user):
        raise Refused(_("You may not decide about changes of the catalogue."))
    if approve:
        if request_obj.action == "approval_off":
            policy = CataloguePolicy.get()
            policy.approval_required = False
            policy.save(update_fields=["approval_required", "changed_at"])
            _log(user, "policy", "approval", CHANGE, "approval switched off")
        else:
            apply(request_obj.kind, request_obj.key, request_obj.action, user)
    request_obj.decision = (
        BlockRequest.APPROVED if approve else BlockRequest.CANCELLED if own else BlockRequest.REJECTED
    )
    request_obj.decided_by, request_obj.decided_at = user, timezone.now()
    request_obj.save(update_fields=["decision", "decided_by", "decided_at"])
    if not approve:
        _log(user, request_obj.kind, request_obj.key, CHANGE, "request cancelled" if own else "request rejected")


def change(kind: str, key: str, action: str, user):
    """The way in from the administration: carried out at once, or asked for when the approval is on.
    Returns "asked" or the steps carried out."""
    if approval_required():
        ask(kind, key, action, user)
        return "asked"
    return apply(kind, key, action, user)

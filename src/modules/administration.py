"""
"Building blocks and themes" in the administration (ADR-0143): what the release brings, what is installed, and
the changes, each with a fresh sign-in and in the change history; with the approval switched on, a second account
decides. Shows what a block is and what it brings (its contract), never anything about a person.
"""

from __future__ import annotations

from allauth.account.decorators import reauthentication_required
from django.contrib import messages
from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy, gettext_noop, ngettext
from django.views.decorators.http import require_POST

from core.administration import administration, confirm_step, confirmed, tabs
from core.modules import (
    ACTIVE,
    AREAS,
    GROUPS,
    INACTIVE,
    MODULE_CONDITIONS,
    MODULE_SWITCHES,
    MODULES,
    PACKAGE_SWITCHES,
    SHARE_AREAS,  # noqa: F401
    WITHDRAWN,
    owners,
)

from . import catalogue as C
from .models import BlockRequest, CataloguePolicy

VIEW = "modules.view_cataloguepolicy"
STATE_NAMES = {
    ACTIVE: gettext_lazy("active"),
    WITHDRAWN: gettext_lazy("withdrawn"),
    INACTIVE: gettext_lazy("inactive"),
    None: gettext_lazy("not installed"),
}
ACTION_NAMES = {
    "install": gettext_lazy("Install"),
    "activate": gettext_lazy("Activate"),
    "deactivate": gettext_lazy("Deactivate"),
    "withdraw": gettext_lazy("Withdraw"),
    "uninstall": gettext_lazy("Delete"),
    "update": gettext_lazy("Update"),
    "uninstall_with_blocks": gettext_lazy("Delete with its own building blocks"),
    "approval_off": gettext_lazy("No longer ask for approval"),
}
# what each change needs: install and delete change what the release offers, the others only switch
NEEDS = {
    "install": "modules.install_block",
    "uninstall": "modules.install_block",
    "update": "modules.install_block",
    "uninstall_with_blocks": "modules.install_block",
    "activate": "modules.switch_block",
    "deactivate": "modules.switch_block",
    "withdraw": "modules.switch_block",
}
CONFIRM = {"deactivate", "withdraw", "uninstall", "uninstall_with_blocks"}
EXPLAINED = {
    "install": gettext_lazy("Take it into the offer: people can switch it on."),
    "activate": gettext_lazy("Offer it again and switch it back on for everybody who had it."),
    "withdraw": gettext_lazy("Nobody new gets it; whoever has it keeps it."),
    "deactivate": gettext_lazy("Off for everybody at once: pages, tiles and reminders disappear, the data stays."),
    "uninstall": gettext_lazy("Take it out of the catalogue. Only possible when nobody has it on any more."),
    "update": gettext_lazy("Take over the newer version that came with this release."),
    "uninstall_with_blocks": gettext_lazy(
        "Take the theme out of the catalogue together with the building blocks "
        "no other theme needs. Blocks people still use stay."
    ),
}
SHOWN_THEMES = 6  # icons of the themes per building block in the list; the rest as "+n"
MEDICAL = {
    "no": gettext_lazy("no"),
    "candidate": gettext_lazy("yes, not certified yet"),
    "certified": gettext_lazy("yes, certified"),
}


def themes_of(key: str, states) -> list[dict]:
    """The themes that bring a building block, with their icons (ADR-0144)."""
    return [
        {
            "key": t,
            "name": C.shipped("theme")[t].name,
            "icon": C.shipped("theme")[t].icon,
            "installed": states.get(("theme", t)) is not None,
        }
        for t in C.containers(key)
    ]


def _also(kind: str, key: str, action: str) -> list:
    """What a change brings along or takes along, for the page."""
    try:
        steps = C.plan(kind, key, action)
    except KeyError:
        return []
    return [
        {"name": _name(k, s), "action": ACTION_NAMES.get(a, a)} for k, s, a in steps if (k, s) != (kind, key)
    ]  # a box to tick: they take something away from people


# The change history in German (stored in English, as everywhere in the administration).
HISTORY = {
    "installed": gettext_noop("installed"),
    "activated": gettext_noop("activated"),
    "deactivated": gettext_noop("deactivated"),
    "withdrawn": gettext_noop("withdrawn"),
    "deleted from the catalogue": gettext_noop("deleted from the catalogue"),
    "updated": gettext_noop("updated"),
    "request rejected": gettext_noop("request rejected"),
    "request cancelled": gettext_noop("request cancelled"),
    "approval switched on": gettext_noop("approval switched on"),
    "approval switched off": gettext_noop("approval switched off"),
    "for groups": gettext_noop("given to groups only (trial)"),
    "for everybody": gettext_noop("for everybody"),
}


def history_text(message: str) -> str:
    if message.startswith("asked: "):
        return _("asked for: %(change)s") % {"change": history_text(message[len("asked: ") :])}
    return _(HISTORY[message]) if message in HISTORY else message


def offered_actions(user, kind: str, key: str) -> list[str]:
    """The changes the rules allow now and this account may make (no button without both)."""
    found = []
    for action in C.ACTIONS:
        if not (user.is_superuser or user.has_perm(NEEDS[action])):
            continue
        try:
            C.check(kind, key, action, people=False)
        except C.Refused:
            continue
        found.append(action)
    return found


def _row(user, kind, key, item, states, *, detail=False, groups=None):
    current = states.get((kind, key))
    trial = C.audiences().get((kind, key))
    row = {
        "trial": None if trial is None else [groups[g] for g in trial if g in (groups or {})],
        "kind": kind,
        "key": key,
        "item": item,
        "state": current,
        "state_name": STATE_NAMES[current],
        "source": getattr(item, "source", "code"),
        "version": getattr(item, "version", 1),
        "medical": item.medical,
        "medical_name": MEDICAL.get(item.medical, item.medical),
        "actions": [
            (a, ACTION_NAMES[a], EXPLAINED[a], _also(kind, key, a) if detail else [])
            for a in offered_actions(user, kind, key)
        ],
    }
    if kind == "module":
        themes = themes_of(key, states)
        row.update(
            themes=themes[:SHOWN_THEMES],
            more=max(0, len(themes) - SHOWN_THEMES),
            all_themes=themes,
            shared="shared" if len(themes) > 1 else "own" if themes else "none",
        )
    return row


@administration(VIEW)
def blocks(request):
    states = C.states()
    groups = _groups()
    modules = [_row(request.user, "module", k, m, states, groups=groups) for k, m in C.shipped("module").items()]
    themes = [_row(request.user, "theme", k, p, states, groups=groups) for k, p in C.shipped("theme").items()]
    counts = {
        "installed": sum(1 for r in modules + themes if r["state"] is not None),
        "available": sum(1 for r in modules + themes if r["state"] is None),
    }
    shown = request.GET.get("state", "")
    every = modules + themes
    filters = (
        [("", _("all"), len(every))]
        + [
            (s or "none", STATE_NAMES[s], sum(1 for r in every if r["state"] == s))
            for s in (None, ACTIVE, WITHDRAWN, INACTIVE)
        ]
        + [("trial", _("for groups only"), sum(1 for r in every if r["trial"] is not None))]
    )
    if shown == "trial":
        modules = [r for r in modules if r["trial"] is not None]
        themes = [r for r in themes if r["trial"] is not None]
    elif shown:
        wanted = None if shown == "none" else shown
        modules = [r for r in modules if r["state"] == wanted]
        themes = [r for r in themes if r["state"] == wanted]
    by_area = [{"area": a, "rows": [r for r in modules if r["item"].area == a.key]} for a in AREAS.values()]
    rest = [r for r in modules if r["item"].area not in AREAS]
    if rest:
        by_area.append({"area": None, "rows": rest})
    by_group = [{"group": g, "rows": [r for r in themes if r["item"].group == g.key]} for g in GROUPS.values()]
    ungrouped = [r for r in themes if r["item"].group not in GROUPS]
    if ungrouped:
        by_group.insert(0, {"group": None, "rows": ungrouped})
    waiting = list(BlockRequest.objects.filter(decision=BlockRequest.WAITING).select_related("asked_by"))
    for w in waiting:
        w.name = _name(w.kind, w.key)
        w.action_name = ACTION_NAMES.get(w.action, w.action)
        w.mine = w.asked_by_id == request.user.pk
    return render(
        request,
        "administration/blocks.html",
        {
            "areas": [a for a in by_area if a["rows"]],
            "groups": [g for g in by_group if g["rows"]],
            "waiting": waiting,
            "may_approve": C.may_approve(request.user),
            "policy": CataloguePolicy.get(),
            "counts": counts,
            "tabs": tabs(request, "state", filters, shown),
            "shown": shown,
        },
    )


def _groups() -> dict:
    from accounts.models import PersonGroup

    return {g.pk: g for g in PersonGroup.objects.order_by("name")}


@administration(VIEW)
@require_POST
@reauthentication_required
def block_audience(request, kind, key):
    """For everybody, or for groups only: a trial before everybody gets it (request, 2026-12-10, ADR-0146)."""
    if kind not in ("module", "theme") or key not in C.shipped(kind):
        raise Http404
    if not (request.user.is_superuser or request.user.has_perm("modules.switch_block")):
        raise PermissionDenied
    from accounts.models import PersonGroup

    if request.POST.get("everyone") == "yes":
        changed = C.set_audience(kind, key, None, request.user)
        messages.success(request, _("For everybody now."))
    else:
        chosen = {int(g) for g in request.POST.getlist("groups") if g.isdigit()}
        chosen &= set(PersonGroup.objects.filter(pk__in=chosen).values_list("pk", flat=True))
        if not chosen:
            messages.error(request, _("Choose at least one group, or give it to everybody."))
            return redirect("administration:block", kind, key)
        changed = C.set_audience(kind, key, chosen, request.user)
        messages.success(request, _("Only for the chosen groups now. Everybody else does not see it."))
    along = [_name(k, s) for k, s in changed if (k, s) != (kind, key)]
    if along:
        messages.info(request, _("Along with it: %(steps)s.") % {"steps": ", ".join(str(x) for x in along)})
    return redirect("administration:block", kind, key)


def _name(kind: str, key: str):
    if kind == "policy":
        return _("Approval of changes")
    found = C.shipped(kind).get(key)
    return found.name if found else key


@administration(VIEW)
def block_detail(request, kind, key):
    if kind not in ("module", "theme"):
        raise Http404
    item = C.shipped(kind).get(key)
    if item is None:
        raise Http404
    states = C.states()
    groups = _groups()
    row = _row(request.user, kind, key, item, states, detail=True, groups=groups)
    row["actions"].sort(key=lambda a: a[0] in CONFIRM)  # by consequence: what works on many last (AP4)
    facts = contract(kind, item, states)
    trial = C.audiences().get((kind, key))
    entries = [
        (e, history_text(e.change_message))
        for e in LogEntry.objects.filter(object_repr=f"{kind}:{key}")
        .select_related("user")
        .order_by("-action_time")[:50]
    ]
    return render(
        request,
        "administration/block.html",
        {
            "row": row,
            "item": item,
            "facts": facts,
            "history": entries,
            "confirm": CONFIRM,
            "groups": list(groups.values()),
            "chosen": set(trial or ()),
            "along": [MODULES[m].name for m in C.only_here(key) if m in MODULES] if kind == "theme" else [],
            "may_audience": request.user.is_superuser or request.user.has_perm("modules.switch_block"),
            "waiting": BlockRequest.objects.filter(kind=kind, key=key, decision=BlockRequest.WAITING).first(),
        },
    )


def contract(kind: str, item, states) -> dict:
    """What the block is and what it brings, in the terms of the contract (docs/bausteine.md)."""
    from django.urls import get_resolver

    def names(keys):
        return [
            {"key": k, "name": MODULES[k].name if k in MODULES else k, "state": STATE_NAMES[states.get(("module", k))]}
            for k in keys
        ]

    if kind == "theme":
        from .themes import BY_KEY

        theme = BY_KEY.get(item.key)
        return {
            "modules": names(item.modules),
            "group": GROUPS.get(item.group),
            "page": theme.url_name if theme else "",
            "for_whom": item.for_whom,
            "switch": PACKAGE_SWITCHES.get(item.key, ""),
        }
    pages = sorted({f"{ns}:{name}" for ns, name in _url_names(get_resolver()) if item.key in owners(ns, name)})
    return {
        "area": AREAS.get(item.area),
        "requires": names(item.requires),
        "required_by": names(C.requirers(item.key)),
        "themes": [{"key": t, "name": C.shipped("theme")[t].name} for t in C.containers(item.key)],
        "pages": pages,
        "data": item.data,
        "share_areas": [a for a, feeding in SHARE_AREAS.items() if item.key in feeding],
        "switch": MODULE_SWITCHES.get(item.key, ""),
        "condition": item.key in MODULE_CONDITIONS,
        "purpose": item.purpose,
        "advanced": item.advanced,
    }


def _url_names(resolver, namespace=""):
    from django.urls import URLPattern, URLResolver

    for p in resolver.url_patterns:
        if isinstance(p, URLResolver):
            yield from _url_names(p, p.namespace or namespace)
        elif isinstance(p, URLPattern) and p.name:
            yield namespace, p.name


@administration(VIEW)
@require_POST
@reauthentication_required
def block_action(request, kind, key, action):
    if action not in C.ACTIONS or kind not in ("module", "theme"):
        raise Http404
    if not (request.user.is_superuser or request.user.has_perm(NEEDS[action])):
        raise PermissionDenied
    back = redirect("administration:block", kind, key)
    name = str(_name(kind, key))
    if action in CONFIRM and not confirmed(request, name):
        return confirm_step(
            request,
            title=_("%(change)s: %(name)s") % {"change": ACTION_NAMES[action], "name": name},
            word=name,
            back=reverse("administration:block", args=[kind, key]),
            button=ACTION_NAMES[action],
            what=EXPLAINED[action],
            whom=_whom(kind, key),
        )
    try:
        done = C.change(kind, key, action, request.user)
    except C.Refused as exc:
        messages.error(request, str(exc))
        return back
    if done == "asked":
        messages.success(request, _("Asked for. Another account with the right to approve decides."))
    else:
        messages.success(request, _("Done: %(change)s.") % {"change": ACTION_NAMES[action]})
        along = [f"{_name(k, s)} ({ACTION_NAMES[a]})" for k, s, a in done if (k, s) != (kind, key)]
        if along:
            messages.info(request, _("Along with it: %(steps)s.") % {"steps": ", ".join(str(x) for x in along)})
    return back


def _whom(kind: str, key: str) -> str:
    """Who a change of a building block or theme concerns. Building blocks are not counted per person (in_use gives
    one answer, never a number); themes come from the weekly sums (ADR-0122)."""
    if kind == "theme":
        from core.usage import summary

        found = next((row["counts"][-1] for row in summary(1)["topics"] if row["key"] == key), None)
        if found is not None:
            return ngettext(
                "Everybody who has it on: %(n)d account at the last weekly count.",
                "Everybody who has it on: %(n)d accounts at the last weekly count.",
                found,
            ) % {"n": found}
    return _("Everybody who has it on. People are not counted per building block.")


@administration(VIEW)
@require_POST
@reauthentication_required
def block_request(request, pk):
    found = get_object_or_404(BlockRequest, pk=pk)
    approve = request.POST.get("decision") == "approve"
    try:
        C.decide(found, request.user, approve)
    except C.Refused as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, _("Approved and carried out.") if approve else _("Not carried out."))
    return redirect("administration:blocks")


@administration(VIEW)
@require_POST
@reauthentication_required
def block_policy(request):
    """Approval on: at once, by an account with all permissions. Off: approved by a second account too, so that
    the approval cannot be switched off and around in one go."""
    if not request.user.is_superuser:
        raise PermissionDenied
    from django.contrib.admin.models import CHANGE

    policy = CataloguePolicy.get()
    word = _("APPROVAL")
    if request.POST.get("approval") in ("on", "off") and not confirmed(request, word):
        on = request.POST.get("approval") == "on"
        n = sum(
            1
            for u in get_user_model().objects.filter(is_active=True).filter(Q(is_staff=True) | Q(is_superuser=True))
            if u.has_perm("modules.switch_block") or u.has_perm("modules.install_block")
        )
        return confirm_step(
            request,
            word=word,
            back=reverse("administration:blocks"),
            title=_("Switch on the approval by a second account") if on else _("Switch off the approval"),
            button=_("Switch on") if on else _("Ask to switch off"),
            what=_(
                "From now on every change of building blocks and themes waits until a second account with the right "
                "to approve agrees."
            )
            if on
            else _("Changes are carried out at once again. A second account has to agree to switching it off."),
            whom=ngettext(
                "%(n)d administration account that changes building blocks.",
                "%(n)d administration accounts that change building blocks.",
                n,
            )
            % {"n": n},
        )
    if request.POST.get("approval") == "on" and not policy.approval_required:
        policy.approval_required = True
        policy.save(update_fields=["approval_required", "changed_at"])
        C._log(request.user, "policy", "approval", CHANGE, "approval switched on")
        messages.success(request, _("From now on every change waits for the approval of a second account."))
    elif request.POST.get("approval") == "off" and policy.approval_required:
        try:
            C.ask("policy", "approval", "approval_off", request.user)
        except C.Refused as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, _("Asked for. Another account with the right to approve decides."))
    return redirect("administration:blocks")

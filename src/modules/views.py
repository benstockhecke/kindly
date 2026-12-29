"""The page "Modules and packages" (ADR-0058)."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from core import spa
from core.rls import ensure_subject

from . import service as S
from .registry import AREAS, GROUPS, MODULES, PACKAGES

CONSENT_MODULE = "skills"  # asks about urges: the person confirms (ADR-0042)

# The guided start (ADR-0068): what occupies the person, and the packages that
# answer it; from about forty the check-ups are suggested as well.
CONCERNS = (
    ("low_mood", gettext_lazy("Low mood, no drive"), ("depression",)),
    ("feelings", gettext_lazy("Strong feelings, tension"), ("tension",)),
    ("stress", gettext_lazy("Stress, no rest"), ("stress",)),
    ("sleep", gettext_lazy("Sleeping badly"), ("sleepcare",)),
    ("apnoea", gettext_lazy("Sleep apnoea, CPAP"), ("sleep",)),
    ("pressure", gettext_lazy("Blood pressure"), ("bloodpressure",)),
    ("weight", gettext_lazy("Losing weight"), ("weight",)),
    ("underweight", gettext_lazy("Gaining weight"), ("underweight",)),
    ("eating", gettext_lazy("Eating more consciously"), ("eating",)),
    ("pain", gettext_lazy("Pain, back, migraine"), ("pain",)),
    ("cycle", gettext_lazy("Cycle, wish for a child, pregnancy"), ("women",)),
    ("menopause", gettext_lazy("Menopause"), ("menopause",)),
    ("men", gettext_lazy("Men's health"), ("men",)),
    ("meds", gettext_lazy("Medication, a chronic illness"), ("chronic",)),
    ("fitness", gettext_lazy("Staying fit, training"), ("fitness",)),
)
AGES = (("young", gettext_lazy("under 40")), ("middle", gettext_lazy("40 to 60")), ("older", gettext_lazy("over 60")))
SUGGESTED = 4


def suggestions(concerns, age: str) -> list[str]:
    """The packages for what the person ticked, at most four; the check-ups
    from forty on."""
    found = []
    for key, _label, packages in CONCERNS:
        if key in concerns:
            found += [p for p in packages if p not in found]
    if age in ("middle", "older") and "checkups" not in found:
        found.append("checkups")
    return found[:SUGGESTED]


def _recommended(user) -> list:
    """Packages a professional recommended (careplan task "package")."""
    from careplan.models import SUGGESTED, Task
    from planner.views import _names

    tasks = list(Task.objects.filter(subject_id=user.subject_id, kind="package", status=SUGGESTED))
    names = _names(tasks)
    return [
        {"task": t, "package": PACKAGES[t.spec["package"]], "by": names.get(t.suggested_by, "")}
        for t in tasks
        if t.spec.get("package") in PACKAGES
    ]


def act(request, post) -> str:
    """Switch a package or a module on or off, save the single modules, decline a recommendation: what the page's
    forms and the API send. Returns where to go next; what there is to say goes to the messages (the page is
    loaded again afterwards, since menu and tabs follow the modules)."""
    user = request.user
    ensure_subject(user.subject_id)
    on = S.active(user)
    here = reverse("modules:index")
    action = post.get("action")
    consent = post.get("consent") == "on"
    if action == "package" and post.get("package") in PACKAGES:
        package = PACKAGES[post["package"]]
        if CONSENT_MODULE in package.modules and CONSENT_MODULE not in on and not consent:
            messages.error(request, _("Please confirm the note about urges for the module “Skills and tension”."))
            return f"{here}?package={package.key}#consent"
        S.add_package(user, package.key)
        _accept_recommendation(user, package.key)
        messages.success(request, _("Added: %(name)s.") % {"name": package.name})
    elif action == "package_off" and post.get("package") in PACKAGES:
        package = PACKAGES[post["package"]]
        off, kept = S.remove_package(user, package.key)
        text = (
            _("Switched off: %(names)s. Your data stays; shared areas are paused until you switch them on again.")
            % {"names": ", ".join(S.names(off))}
            if off
            else _("Package switched off.")
        )
        if kept:
            text += " " + _("Still on, because your other packages hold them: %(names)s.") % {
                "names": ", ".join(S.names(kept))
            }
        messages.success(request, text)
    elif action == "save":
        chosen = [k for k in post.getlist("module") if k in MODULES]
        if CONSENT_MODULE in chosen and CONSENT_MODULE not in on and not consent:
            messages.error(request, _("Please confirm the note about urges for the module “Skills and tension”."))
            return f"{here}#consent"
        before = set(on)
        after = set(S.apply(user, chosen))
        off = before - after
        messages.success(
            request,
            _("Saved.")
            + (
                " "
                + _("Switched off: %(names)s. Your data stays; shared areas are paused until you switch them on again.")
                % {"names": ", ".join(S.names(off))}
                if off
                else ""
            ),
        )
    elif action == "toggle" and post.get("module") in MODULES:
        key = post["module"]
        if key == CONSENT_MODULE and key not in on:
            return f"{here}?missing={key}#consent"
        now_on, also = S.toggle(user, key)
        text = (_("Switched on: %(name)s.") if now_on else _("Switched off: %(name)s.")) % {"name": MODULES[key].name}
        if also:
            text += " " + _("Also off, as they need it: %(names)s.") % {"names": ", ".join(S.names(also))}
        messages.success(request, text)
        tile = post.get("package", "")
        return f"{here}?package={tile}#p-{tile}"
    elif action == "on" and post.get("module") in MODULES:
        key = post["module"]
        if key == CONSENT_MODULE and key not in on and not consent:
            messages.error(request, _("Please confirm the note about urges for the module “Skills and tension”."))
            return f"{here}?missing={key}#consent"
        S.apply(user, [*on, key])
        messages.success(request, _("Switched on: %(name)s.") % {"name": MODULES[key].name})
        target = post.get("next", "")
        if target.startswith("/") and not target.startswith("//"):
            return target
    elif action == "decline":
        _decline(user, post.get("uid"))
    if action == "save":
        return here + "?tab=modules"
    return here


def page_data(request) -> dict:
    """The page "Modules and packages" for the API. The address says the rest: "tab", "package" (highlighted),
    "missing" (a module another page needs), "concern" and "age" (the guided start)."""
    user = request.user
    ensure_subject(user.subject_id)
    on = S.active(user)
    from core.modules import not_offered, switched_off

    off = switched_off(user) | not_offered("module", user)  # also what is not given to this person (ADR-0145)
    tab = "modules" if request.GET.get("tab") == "modules" else "packages"
    fed = S.fed_by_sources(user.subject_id)  # ADR-0082
    groups = [
        {
            "area": a,
            "modules": [
                {"m": m, "on": m.key in on, "in": _packages_of(m.key), "fed": fed.get(m.key)}
                for m in MODULES.values()
                if m.area == a.key and (m.key in on or m.key not in off)
            ],
        }
        for a in AREAS.values()
    ]
    for g in groups:
        g["on"] = sum(1 for x in g["modules"] if x["on"])
    highlight = request.GET.get("package")
    packages = S.packages_on(user)
    from core.modules import packages_switched_off

    hidden = packages_switched_off(user)
    cards = {p.key: _package(p, on, packages, fed) for p in PACKAGES.values() if p.key not in hidden}
    package_groups = []
    for g in GROUPS.values():
        members = [cards[p.key] for p in PACKAGES.values() if p.group == g.key and p.key in cards]
        if members:
            package_groups.append(
                {
                    "group": g,
                    "packages": members,
                    "on": sum(1 for x in members if x["active"]),
                    "open": any(x["p"].key == highlight for x in members),
                }
            )
    concerns = request.GET.getlist("concern")
    age = request.GET.get("age", "")
    asked = "concern" in request.GET or "age" in request.GET
    return present(
        request,
        {
            "tab": tab,
            "groups": groups,
            "package_groups": package_groups,
            "loose": [cards[p.key] for p in PACKAGES.values() if not p.group and p.key in cards],
            "concerns": CONCERNS,
            "ages": AGES,
            "chosen": concerns,
            "age": age,
            "asked": asked,
            "suggested": [cards[k] for k in suggestions(concerns, age)] if asked else [],
            "first_time": set(on) <= {"diary", "visit", "emergency"},
            "recommended": _recommended(user),
            "missing": MODULES.get(request.GET.get("missing", "")),
            "highlight": highlight,
            "consent_needed": CONSENT_MODULE not in on,
            "consent_text": _consent_text(),
            "from_sources": _from_sources(fed, on),
        },
    )


def present(request, c) -> dict:
    """What page_data gathered, as the app gets it: plain texts, no objects."""
    consent = c["consent_needed"]

    def package(x) -> dict:
        p = x["p"]
        return {
            "key": p.key,
            "name": str(p.name),
            "icon": p.icon,
            "for_whom": str(p.for_whom),
            "description": str(p.description),
            "active": x["active"],
            "complete": x["complete"],
            "question": str(x["question"]),
            "count_on": x["count_on"],
            "count": x["count"],
            "consent": bool(consent and CONSENT_MODULE in p.modules),
            "modules": [
                {"key": m["key"], "name": str(m["name"]), "on": m["on"], "sources": [str(n) for n in m["sources"]]}
                for m in x["modules"]
            ],
        }

    missing = c["missing"]
    return {
        "tab": c["tab"],
        "missing": {
            "key": missing.key,
            "name": str(missing.name),
            "description": str(missing.description),
            "icon": missing.icon,
            "consent": bool(consent and missing.key == CONSENT_MODULE),
        }
        if missing
        else None,
        "recommended": [
            {
                "uid": str(r["task"].uid),
                "key": r["package"].key,
                "name": str(r["package"].name),
                "description": str(r["package"].description),
                "icon": r["package"].icon,
                "by": str(r["by"] or _("Your therapist")),
                "consent": bool(consent and CONSENT_MODULE in r["package"].modules),
            }
            for r in c["recommended"]
        ],
        "sources": [str(n) for n in c["from_sources"]["sources"]],
        "from_sources": [
            {"key": x["m"].key, "name": str(x["m"].name), "on": x["on"], "sources": [str(n) for n in x["sources"]]}
            for x in c["from_sources"]["modules"]
        ],
        "connect": reverse("sources:index"),
        "first_time": c["first_time"],
        "asked": c["asked"],
        "chosen": list(c["chosen"]),
        "age": c["age"],
        "concerns": [{"key": key, "label": str(label)} for key, label, _packages in c["concerns"]],
        "ages": [{"key": key, "label": str(label)} for key, label in c["ages"]],
        "suggested": [package(x) for x in c["suggested"]],
        "loose": [package(x) for x in c["loose"]],
        "groups": [
            {
                "name": str(g["group"].name),
                "icon": g["group"].icon,
                "on": g["on"],
                "open": g["open"],
                "packages": [package(x) for x in g["packages"]],
            }
            for g in c["package_groups"]
        ],
        "areas": [
            {
                "name": str(g["area"].name),
                "icon": g["area"].icon,
                "on": g["on"],
                "modules": [
                    {
                        "key": x["m"].key,
                        "name": str(x["m"].name),
                        "icon": x["m"].icon,
                        "description": str(x["m"].description),
                        "on": x["on"],
                        "sources": [str(n) for n in ((x["fed"] or {}).get("mine") or [])]
                        if "*" not in x["m"].data
                        else [],
                        "advanced": bool(x["m"].advanced),
                        "packages": ", ".join(str(n) for n in x["in"]),
                    }
                    for x in g["modules"]
                ],
            }
            for g in c["groups"]
            if g["modules"]
        ],
        "highlight": c["highlight"] or "",
        "consent_needed": consent,
        "consent_text": str(c["consent_text"]),
    }


# "Modules and packages" is a page of the app (ADR-0162; frontend/src/features/modules); its data: modules/api.py
_PAGE = spa.shell("modules", gettext_lazy("Modules and packages"))


@login_required
def index(request):
    if request.user.accompanies:
        raise Http404
    if request.method == "POST":
        return redirect(act(request, request.POST))
    return _PAGE(request)


index.spa_frame = "modules"  # type: ignore[attr-defined]  # an address of the app (core.spa.routes)


@login_required
def menu(request):
    """The person's own menu (ADR-0178): which places stand in the row, which under "More", and in which order.
    Every step is a small form of its own, so it works by touch, keyboard and screen reader alike."""
    from django.shortcuts import render

    from . import nav

    user = request.user
    if user.accompanies or user.is_staff or user.is_superuser:  # their own navigation (ADR-0157, ADR-0152)
        raise Http404
    shown = nav.context(request)
    row = shown["nav_places"]
    more = [p for p in shown["nav_more"]["areas"] if not p["in_row"]]
    if request.method == "POST":
        keys = [p["key"] for p in (*row, *more)]
        if request.POST.get("move") == "order":  # dragged (static/js/menu.js): the whole order at once
            lists = [[k for k in request.POST.get(name, "").split(",") if k] for name in ("row", "rest")]
            if not nav.put(user, *lists, keys):
                messages.info(
                    request, _("That order does not work: the menu holds one to %(n)s places.") % {"n": nav.BAR_MAX}
                )
            return redirect("modules:menu")
        if not nav.arrange(user, request.POST.get("place", ""), request.POST.get("move", ""), keys):
            if request.POST.get("move") == nav.TO_BAR and len(nav.layout(user)[0]) >= nav.BAR_MAX:
                messages.info(
                    request,
                    _("The row holds %(n)s places. Move one of them under “More” first.") % {"n": nav.BAR_MAX},
                )
        return redirect("modules:menu")
    return render(
        request,
        "modules/menu.html",
        {
            "row": row,
            "more": more,
            "phone": nav.PHONE_BAR,
            "row_max": nav.BAR_MAX,
            "row_full": len(nav.layout(user)[0]) >= nav.BAR_MAX,
            "changed": bool(user.nav_layout),
        },
    )


def _from_sources(fed: dict, on) -> dict:
    """ADR-0082: the person's sources and the modules they fill, on or off;
    modules that work with any data (goals, analyses) are not listed."""
    from .registry import ANY

    mine = sorted({n for f in fed.values() for n in f["mine"]})
    modules = [
        {"m": MODULES[k], "on": k in on, "sources": f["mine"]}
        for k, f in fed.items()
        if f["mine"] and ANY not in MODULES[k].data
    ]
    return {"sources": mine, "modules": modules}


def _package(p, on, packages, fed=None) -> dict:
    """A package's card (ADR-0070): on or off as the person chose it; each
    block can be switched on its own."""
    active = p.key in packages
    going = S.package_removal(on, p.key, packages) if active else []
    question = (
        _("Switch off: %(names)s? The other blocks stay, as your other packages hold them. Your data stays.")
        % {"names": ", ".join(S.names(going))}
        if going
        else _("Switch the package off? All its blocks stay on, as your other packages hold them.")
    )
    count_on = len(set(p.modules) & on)
    return {
        "p": p,
        "active": active,
        "complete": active and count_on == len(p.modules),
        "question": question,
        # ADR-0082: the person's sources that fill a module, marked on its chip
        "modules": [
            {
                "key": k,
                "name": MODULES[k].name,
                "on": k in on,
                "sources": (fed or {}).get(k, {}).get("mine", []) if "*" not in MODULES[k].data else [],
            }
            for k in p.modules
        ],
        "count_on": count_on,
        "count": len(p.modules),
    }


def _packages_of(module: str) -> list:
    return [p.name for p in PACKAGES.values() if module in p.modules]


def _consent_text():
    from mind.topics import TOPICS

    return TOPICS["tension"].consent


def _accept_recommendation(user, key) -> None:
    from careplan.models import ENDED, SUGGESTED, Task

    Task.objects.filter(subject_id=user.subject_id, kind="package", status=SUGGESTED, spec__package=key).update(
        status=ENDED
    )


def _decline(user, uid) -> None:
    import uuid

    from careplan.models import DECLINED, SUGGESTED, Task

    try:
        Task.objects.filter(
            subject_id=user.subject_id, kind="package", status=SUGGESTED, uid=uuid.UUID(str(uid))
        ).update(status=DECLINED)
    except ValueError:
        pass

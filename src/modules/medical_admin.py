"""
"Medical functions" and "Groups" in the administration (ADR-0145).

Medical functions: every part that would make kindly a medical device (core.medical), each switchable and given to
groups of users (or everybody). The emergency stop turns all of them off at once ("only a wellness product");
switching one back on makes the central state "on" without switching the others on. What the server does not allow
cannot be switched on here. Changes need an owner and a fresh sign-in, and are in the change history.
request, 2026-12-09: "Der allgemeine Schalter ist eher wie ein Notaus. Ansonsten verwalte ich die medizinischen
Funktionen nach Zugehörigkeit zu einer Gruppe eines Nutzers."

Groups: personal and professional accounts put together by the administration (accounts.PersonGroup). The members
of a group that gets medical functions are changed only by an owner (ADR-0150).
"""

from __future__ import annotations

from allauth.account.decorators import reauthentication_required
from django import forms
from django.contrib import messages
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy, gettext_noop, ngettext
from django.views.decorators.http import require_POST

from accounts import groups as G
from accounts.models import ADMIN, PersonGroup
from core import medical
from core.administration import administration, confirm_step, confirmed

HISTORY = {
    "switched on": gettext_noop("switched on"),
    "switched off": gettext_noop("switched off"),
    "for everybody": gettext_noop("for everybody"),
    "for groups": gettext_noop("for groups only"),
    "all switched off": gettext_noop("emergency stop: all medical functions switched off"),
    "group given": gettext_noop("given to a group"),
    "group taken": gettext_noop("taken from a group"),
    "server allowed": gettext_noop("server switch: allowed"),
    "server forbidden": gettext_noop("server switch: not allowed"),
    "server environment": gettext_noop("server switch: as the environment says"),
}


def _log(user, key: str, message: str) -> None:
    from django.contrib.contenttypes.models import ContentType

    from core.models import MedicalPart

    LogEntry.objects.create(
        user_id=user.pk,
        content_type=ContentType.objects.get_for_model(MedicalPart),
        object_id="",
        object_repr=f"medical:{key}",
        action_flag=CHANGE,
        change_message=message,
    )


def _save(key: str, **values) -> None:
    from core.models import MedicalPart

    MedicalPart.objects.update_or_create(key=key, defaults=values)
    medical.invalidate()


def _rows():
    all_groups = {g.pk: g for g in PersonGroup.objects.all()}
    found = []
    decided = medical.rows()
    for key, part in medical.parts().items():
        row = decided.get(key)
        found.append(
            {
                "key": key,
                "part": part,
                "server": medical.server_allows(key),
                "on": medical.is_on(key),
                "everyone": row is None or row[1],
                "groups": [all_groups[g] for g in (row[2] if row else ()) if g in all_groups],
            }
        )
    return found, list(all_groups.values())


@administration("core.view_medicalpart")
def medical_parts(request):
    rows, groups = _rows()
    on, total = medical.central()
    history = [
        (e, _(HISTORY.get(e.change_message, e.change_message)))
        for e in LogEntry.objects.filter(object_repr__startswith="medical:")
        .select_related("user")
        .order_by("-action_time")[:30]
    ]
    names = {r["key"]: r["part"].name for r in rows}
    switches = [
        {
            "setting": setting,
            "environment": medical.environment(setting),
            "word": medical.overridden(setting),
            "allows": medical.switch(setting),
            "parts": [p.name for p in medical.parts().values() if p.setting == setting],
        }
        for setting in medical.switches()
    ]
    return render(
        request,
        "administration/medical.html",
        {
            "rows": rows,
            "groups": groups,
            "on": on,
            "total": total,
            "history": history,
            "names": names,
            "switches": switches,
            "may_change": request.user.is_superuser,
        },
    )


@administration("core.view_medicalpart")
@require_POST
@reauthentication_required
def medical_change(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    action, key = request.POST.get("action"), request.POST.get("key", "")
    back = reverse("administration:medical")
    if action == "all_off":  # the emergency stop: off whatever each was; switched back on one by one
        word = _("EMERGENCY STOP")
        if not confirmed(request, word):
            n = reach([k for k in medical.parts() if medical.is_on(k)])
            return confirm_step(
                request,
                title=_("Emergency stop"),
                word=word,
                back=back,
                button=_("Switch all off"),
                what=_(
                    "Every medical function is switched off at once, whatever each was: only the "
                    "wellness product remains. They are switched back on one by one."
                ),
                whom=ngettext(
                    "%(n)d account that has a medical function now loses it.",
                    "%(n)d accounts that have a medical function now lose it.",
                    n,
                )
                % {"n": n},
            )
        for k in medical.parts():
            _save(k, on=False)
        _log(request.user, "all", "all switched off")
        messages.success(request, _("All medical functions are off: only the wellness product."))
        return redirect("administration:medical")
    if action in ("server_allow", "server_forbid", "server_environment"):
        # request, 2026-12-16: the server switches can be set here as well
        setting = request.POST.get("setting", "")
        if setting not in medical.switches():
            raise Http404
        if action == "server_allow" and not confirmed(request, _("ALLOW")):
            return confirm_step(
                request,
                title=_("Allow %(setting)s") % {"setting": setting},
                word=_("ALLOW"),
                back=back,
                button=_("Allow"),
                what=_(
                    "The server switch %(setting)s allows its functions, whatever the server's environment says. "
                    "Functions without a decision of their own are on for everybody from now on."
                )
                % {"setting": setting},
                whom=ngettext("%(n)d account can get them.", "%(n)d accounts can get them.", reach([]))
                % {"n": reach([])},
            )
        if action == "server_environment":
            from core.models import MedicalPart

            MedicalPart.objects.filter(key=medical.SERVER + setting).delete()
            medical.invalidate()
        else:
            _save(medical.SERVER + setting, on=action == "server_allow")
        _log(
            request.user,
            medical.SERVER + setting,
            {"server_allow": "server allowed", "server_forbid": "server forbidden"}.get(action, "server environment"),
        )
        messages.success(request, _("Saved."))
        return redirect(f"{back}#server-switches")
    if key not in medical.parts():
        raise Http404
    name = medical.parts()[key].name
    if action in ("on", "off"):
        if action == "on" and not medical.server_allows(key):
            messages.error(request, _("The server does not allow this function; it is set there."))
            return redirect("administration:medical")
        if action == "on" and not confirmed(request, _("SWITCH ON")):
            n = reach([key])
            return confirm_step(
                request,
                title=_("Switch on “%(name)s”") % {"name": name},
                word=_("SWITCH ON"),
                back=back,
                button=_("Switch on"),
                what=_("“%(name)s” is switched on: from now on it is a part of a medical device.") % {"name": name},
                whom=ngettext("%(n)d account gets it.", "%(n)d accounts get it.", n) % {"n": n},
            )
        _save(key, on=action == "on")
        _log(request.user, key, "switched on" if action == "on" else "switched off")
    elif action == "audience":
        chosen = [
            int(g)
            for g in request.POST.getlist("groups")
            if g.isdigit() and PersonGroup.objects.filter(pk=int(g)).exists()
        ]
        everyone = request.POST.get("everyone") == "yes"  # otherwise only these groups (none: nobody)
        if everyone and not confirmed(request, _("FOR EVERYBODY")):
            n = reach([])
            return confirm_step(
                request,
                title=_("“%(name)s” for everybody") % {"name": name},
                word=_("FOR EVERYBODY"),
                back=back,
                button=_("Give to everybody"),
                what=_("“%(name)s” is given to everybody, no longer only to groups.") % {"name": name},
                whom=ngettext(
                    "All %(n)d personal and professional account.", "All %(n)d personal and professional accounts.", n
                )
                % {"n": n},
            )
        _save(key, everyone=everyone, groups=[] if everyone else chosen)
        _log(request.user, key, "for everybody" if everyone else "for groups")
    else:
        raise Http404
    messages.success(request, _("Saved."))
    return redirect(f"{request.path.rsplit('change/', 1)[0]}#part-{key.replace(':', '-')}")


def reach(keys) -> int:
    """How many personal and professional accounts get these functions: all when one of them is for everybody (or
    no key is given), else the members of the groups it is given to."""
    people = get_user_model().objects.filter(is_active=True).exclude(account_type=ADMIN)
    decided = medical.rows()
    groups = set()
    for k in keys or [None]:
        row = decided.get(k) if k else None
        if row is None or row[1]:
            return people.count()
        groups.update(row[2])
    return people.filter(pk__in=PersonGroup.objects.filter(pk__in=groups).values("members")).distinct().count()


# --- Groups of people -------------------------------------------------------------------------------------------


class GroupForm(forms.ModelForm):
    class Meta:
        model = PersonGroup
        fields = ["name", "description"]


@administration("accounts.view_persongroup")
def group_list(request):
    if request.method == "POST":  # creating used to be below the list; the form has its own page now (AP4)
        return group_new(request)
    found = PersonGroup.objects.all()
    used = {
        g: [
            medical.parts()[k].name
            for k, row in medical.rows().items()
            if not row[1] and g in row[2] and k in medical.parts()
        ]
        for g in found.values_list("pk", flat=True)
    }
    protected = medical.protected_groups()
    return render(
        request,
        "administration/groups.html",
        {
            "groups": [
                {"g": g, "count": g.members.count(), "parts": used.get(g.pk, []), "protected": g.pk in protected}
                for g in found
            ]
        },
    )


@administration("accounts.add_persongroup")
def group_new(request):
    """A new group, on a page of its own (ADR-0152, AP4)."""
    form = GroupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        group = form.save()
        LogEntry.objects.log_actions(
            request.user.pk, PersonGroup.objects.filter(pk=group.pk), 1, change_message="created", single_object=True
        )
        return redirect("administration:group", group.pk)
    return render(request, "administration/group_new.html", {"form": form})


@administration("accounts.view_persongroup")
def group_detail(request, pk):
    group = get_object_or_404(PersonGroup, pk=pk)
    # A group that gets medical functions: whoever changes its members switches those functions for people, which
    # only owners may (ADR-0150). Deleting it too: its members would lose them.
    protected = group.pk in medical.protected_groups()
    may = request.user.has_perm("accounts.change_persongroup") and (request.user.is_superuser or not protected)
    if request.method == "POST":
        if not may:
            raise PermissionDenied
        action = request.POST.get("action")
        if action == "add":
            email = (request.POST.get("email") or "").strip()
            person = get_user_model().objects.filter(email__iexact=email).first()
            if person is None or person.account_type == ADMIN:
                messages.error(request, _("There is no personal or professional account with this address."))
            else:
                G.add(group, person)
                LogEntry.objects.log_actions(
                    request.user.pk,
                    PersonGroup.objects.filter(pk=group.pk),
                    CHANGE,
                    change_message="member added",
                    single_object=True,
                )
                messages.success(request, _("Added."))
        elif action == "remove":
            person = get_object_or_404(get_user_model(), pk=request.POST.get("user"))
            G.remove(group, person)
            LogEntry.objects.log_actions(
                request.user.pk,
                PersonGroup.objects.filter(pk=group.pk),
                CHANGE,
                change_message="member removed",
                single_object=True,
            )
            messages.success(request, _("Removed."))
        elif action == "delete" and request.POST.get("confirm") == "yes":
            if not request.user.has_perm("accounts.delete_persongroup"):
                raise PermissionDenied
            G.delete(group)
            from . import catalogue as C

            C.invalidate()
            messages.success(request, _("The group is deleted."))
            return redirect("administration:groups")
        return redirect("administration:group", group.pk)
    decided = medical.rows()
    parts = [
        {
            "key": k,
            "part": p,
            "on": medical.is_on(k),
            "server": medical.server_allows(k),
            "everyone": decided.get(k) is None or decided[k][1],
            "mine": decided.get(k) is not None and not decided[k][1] and group.pk in decided[k][2],
        }
        for k, p in medical.parts().items()
    ]
    from . import catalogue as C
    from .administration import STATE_NAMES

    states = C.states()
    trials = [
        {"kind": k, "key": s, "name": C.shipped(k)[s].name, "state": STATE_NAMES[states.get((k, s))]}
        for (k, s), given in C.audiences().items()
        if group.pk in given and s in C.shipped(k)
    ]
    return render(
        request,
        "administration/group.html",
        {
            "group": group,
            "trials": trials,
            "members": group.members.order_by("email"),
            "may": may,
            "parts": parts,
            "protected": protected,
            "may_parts": request.user.is_superuser,
            "kinds": {"person": gettext_lazy("Personal account"), "professional": gettext_lazy("Professional account")},
        },
    )


@administration("accounts.view_persongroup")
@require_POST
@reauthentication_required
def group_parts(request, pk):
    """The medical functions of a group (Ben manages them by group, ADR-0145): ticking one gives it to this group,
    and from then on it is only for the groups it is given to; unticking takes it from this group."""
    if not request.user.is_superuser:
        raise PermissionDenied
    group = get_object_or_404(PersonGroup, pk=pk)
    wanted = set(request.POST.getlist("parts"))
    decided = medical.rows()
    mine = {k for k, row in decided.items() if row and not row[1] and group.pk in row[2]}
    if wanted & set(medical.parts()) != mine and not confirmed(request, group.name):
        n = group.members.count()
        given = [str(medical.parts()[k].name) for k in sorted(wanted - mine) if k in medical.parts()]
        taken = [str(medical.parts()[k].name) for k in sorted(mine - wanted) if k in medical.parts()]
        what = " ".join(
            filter(
                None,
                [
                    _("Given to the group: %(names)s.") % {"names": ", ".join(given)} if given else "",
                    _("Taken from the group: %(names)s.") % {"names": ", ".join(taken)} if taken else "",
                ],
            )
        )
        return confirm_step(
            request,
            title=_("Medical functions of “%(name)s”") % {"name": group.name},
            word=group.name,
            back=reverse("administration:group", args=[group.pk]),
            button=_("Save"),
            what=what,
            whom=ngettext("The %(n)d member of the group.", "The %(n)d members of the group.", n) % {"n": n},
        )
    for key in medical.parts():
        row = decided.get(key)
        groups_now = list(row[2]) if row and not row[1] else []
        had = row is not None and not row[1] and group.pk in groups_now
        if key in wanted and not had:
            _save(key, everyone=False, groups=[*groups_now, group.pk])
            _log(request.user, key, "group given")
        elif key not in wanted and had:
            _save(key, everyone=False, groups=[g for g in groups_now if g != group.pk])
            _log(request.user, key, "group taken")
    messages.success(request, _("Saved."))
    return redirect("administration:group", group.pk)

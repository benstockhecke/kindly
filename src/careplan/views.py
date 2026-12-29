"""The plan page (ADR-0051): own tasks and suggestions to decide."""

from __future__ import annotations

import uuid
from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect
from django.utils import formats, timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from core import spa
from core.medical import is_on as medical_is_on
from core.rls import ensure_subject
from reminders.views import WEEKDAYS

from . import adapt
from . import service as S
from .models import ACTIVE, ENDED, SUGGESTED, Task


def form_context(user) -> dict:
    """What the forms for a task offer (also for professionals)."""
    from health.models import Concept
    from questionnaires.instruments import offered, say

    concepts = Concept.objects.in_bulk(list(S.MEASURABLE))
    return {
        "measurable": [(c, concepts[c].name) for c in S.MEASURABLE if c in concepts],
        "instruments": [(i.key, f"{i.name}: {say(i.title)}") for i in offered().values()],
        "weekdays": WEEKDAYS,
        "today": timezone.localdate(),
        "adapt_allowed": medical_is_on("training_adapt"),
        "adapt_bounds": (adapt.LOWEST, adapt.HIGHEST),
    }


def _hevy(subject_id):
    from sources.models import SourceConnection

    return SourceConnection.objects.filter(
        subject_id=subject_id, source="hevy", status=SourceConnection.Status.ACTIVE
    ).first()


def _to_hevy(request, subject_id, task) -> None:
    """Ask the worker to create the plan as a routine in Hevy (ADR-0056)."""
    from sources.actions import CREATE_ROUTINE
    from sources.models import SourceAction

    connection = _hevy(subject_id)
    if connection is None:
        messages.error(request, _("Hevy is not connected."))
        return
    SourceAction.objects.create(
        subject_id=subject_id,
        connection=connection,
        kind=CREATE_ROUTINE,
        ref=str(task.uid),
        payload={
            "title": S.text(task)["title"],
            "notes": S.text(task)["note"],
            "exercises": (adapt.view(task, timezone.localdate()) or {}).get("exercises")
            or task.spec.get("exercises", []),
        },
    )
    messages.success(request, _("%(brand)s creates the routine in Hevy in a moment."))


def _actions(subject_id) -> dict:
    from sources.models import SourceAction

    found = {}
    for a in SourceAction.objects.filter(subject_id=subject_id, kind="create_routine").order_by("created_at"):
        found[a.ref] = a
    return found


def act(request, post) -> bool:
    """What the plan page can do, from ``post``: "add" a task of the person's own, or with the "uid" of one of
    their tasks "accept"/"decline" a suggestion, "tick" today, "feedback" on a session, "keep" last week's amount,
    "adapt_on"/"adapt_off", "link"/"unlink" with another app, "hevy", "end", "delete". False when the task is not
    theirs. What there is to say goes to the messages. For the page's forms and the API."""
    subject_id = request.user.subject_id
    action = post.get("action")
    if action == "add":
        fields, error = S.read(post)
        if fields is None:
            messages.error(request, error)
        else:
            bounds = adapt.read_bounds(post) if fields["kind"] == "training" else None
            if bounds:  # stage C on the person's own plan (ADR-0136): their own choice and bounds
                fields["spec"] = {**fields["spec"], "adapt": bounds}
            S.create_own(subject_id, fields)
            messages.success(request, _("The task is in your plan."))
        return True
    try:
        task = Task.objects.filter(subject_id=subject_id, uid=uuid.UUID(str(post.get("uid")))).first()
    except ValueError:
        task = None
    if task is None:
        return False
    if action in ("accept", "decline") and task.status == SUGGESTED and task.kind == "package":
        return True  # packages are decided where the modules are (ADR-0058)
    if action in ("accept", "decline") and task.status == SUGGESTED:
        S.decide(task, action == "accept")
        messages.success(request, _("Taken into your plan.") if action == "accept" else _("Declined."))
    elif action == "feedback" and task.status == ACTIVE:  # Zielgruppen Z5: "How was it?"
        try:
            day = date.fromisoformat(post.get("day") or "")
        except ValueError:
            day = None
        if day is not None:
            effort, mood = post.get("effort"), post.get("mood")
            S.give_feedback(
                task,
                day,
                int(effort) if effort and effort.isdigit() else None,
                int(mood) if mood and mood.isdigit() else None,
            )
            messages.success(request, _("Thank you. Noted."))
    elif action == "keep" and task.status == ACTIVE:  # stage C (ADR-0135): the person's say comes first
        adapt.keep(task, timezone.localdate())
        messages.success(request, _("This week stays at last week's amount."))
    elif action in ("adapt_on", "adapt_off") and task.status == ACTIVE:  # ADR-0136: the person decides
        adapt.set_on(task, action == "adapt_on", post)
        messages.success(
            request,
            _("From next week on %(brand)s adapts the amount.")
            if action == "adapt_on"
            else _("The plan applies as written again."),
        )
    elif action == "tick" and task.status == ACTIVE:
        from sources import linked

        S.tick(task, timezone.localdate())
        linked.push(subject_id, task, timezone.localdate())  # done in the linked services too (ADR-0139)
    elif action == "link" and task.status == ACTIVE:  # ADR-0139: in Todoist or Habitify, both ways
        from sources import linked

        why = linked.request_link(subject_id, task, post.get("source", ""), post.get("title", ""))
        if why == "title":
            messages.error(request, _("Please give a title of 3 to 120 characters, without links."))
        elif why:
            messages.error(request, _("This cannot be linked now."))
        else:
            messages.success(request, _("%(brand)s sets it up there in a moment."))
    elif action == "unlink":
        from sources import linked

        linked.unlink(subject_id, task, post.get("source", ""))
        messages.success(request, _("The link is ended. What is there stays."))
    elif action == "hevy" and task.status == ACTIVE and task.kind == "training":
        _to_hevy(request, subject_id, task)
    elif action == "end" and task.status == ACTIVE:
        S.end(task)
    elif action == "delete" and task.status != SUGGESTED:
        S.delete(task)
    return True


def _shown(request, r: dict, today) -> dict:
    """One task as the page shows it: what it is and when in the product's words, how it went, and what the
    person can do with it now."""
    from django.template.loader import render_to_string
    from django.urls import reverse
    from django.utils.translation import ngettext

    from core import brand

    task, kind, status = r["task"], r["kind"], r["status"]
    meta = [str(r["kind_label"])]
    if r["times"]:
        meta.append(", ".join(r["times"]))
    span = _("from") + " " + formats.date_format(r["start"], "SHORT_DATE_FORMAT")
    if r["end"]:
        span += " " + _("to") + " " + formats.date_format(r["end"], "SHORT_DATE_FORMAT")
    meta.append(span)
    if r["by"]:
        meta.append(_("suggested by %(who)s") % {"who": r["by"]})
    found, spec = r["adapt"], task.spec or {}
    amount, reasons, paused = "", "", False
    if found and status == SUGGESTED:
        amount = _(
            "%(brand)s may adapt the amount of this plan week by week, between %(low)s %% and %(high)s %% of the "
            "repetitions and weight written here, from how your sessions went. You can keep last week's amount "
            "any time; your professional sees each week."
        ) % {"brand": brand.name(), "low": found["low"], "high": found["high"]}
    elif found:
        amount = _("This week: %(level)s %% of the plan") % {"level": found["level"]}
        reasons, paused = "; ".join(str(w) for w in found["why"]), found["paused"]
    progress = ""
    if r["progress"]:
        done, planned = r["progress"]["done"], r["progress"]["planned"]
        progress = (
            ngettext("filled in once", "filled in %(n)s times", done) % {"n": done}
            if planned is None
            else _("%(done)s of %(planned)s days") % {"done": done, "planned": planned}
        )
    exercises = []
    if kind == "training":
        for e in (found or {}).get("exercises") or spec.get("exercises", []):
            line = f"{e['name']}: {e['sets']} × {e.get('reps') or '–'}"
            exercises.append(line + (f" · {e['weight_kg']} kg" if e.get("weight_kg") else ""))
    history = found["history"] if found and len(found["history"]) > 1 else []
    action = r.get("hevy_action")
    ask = S.open_feedback(task, today) if status == ACTIVE else None
    return {
        "uid": str(r["uid"]),
        "kind": kind,
        "title": str(r["title"]),
        "meta": " · ".join(meta),
        "note": r["note"],
        "amount": amount,
        "amount_suggested": bool(found and status == SUGGESTED),
        "reasons": reasons,
        "help": render_to_string("mind/_help.html", request=request).strip() if paused else "",
        "adapt_stopped": bool(not found and (spec.get("adapt") or {}).get("off") and r["adapt_switch"]),
        "exercises": exercises,
        "progress": progress,
        "feedback": [
            {
                "day": formats.date_format(f["day"], "D d.m."),
                "effort": "–" if f["effort"] is None else str(f["effort"]),
                "mood": str(f["mood"] or "–"),
            }
            for f in r["feedback"]
        ],
        "history": [
            {
                "week": _("from") + " " + formats.date_format(w["week"], "d.m."),
                "level": w["level"],
                "why": "; ".join(str(x) for x in w["why"]),
            }
            for w in history
        ],
        "replaces": bool(r["replaces"]),
        "ticked": status == ACTIVE and today.isoformat() in task.done_days,
        "href": {
            "measure": reverse("health:own"),
            "questionnaire": reverse("questionnaires:fill", args=[spec["key"]]) if spec.get("key") else "",
        }.get(kind, ""),
        "hevy": (action.status if action else "none") if kind == "training" and r["hevy"] else "",
        "hevy_missing": list((action.result or {}).get("missing") or []) if action and action.status == "done" else [],
        "can_keep": bool(found and found["can_keep"]),
        "adapt_switch": r["adapt_switch"] or "",
        "adapt_fixed": [spec["adapt"]["low"], spec["adapt"]["high"]] if spec.get("adapt") else None,
        "links": [{k: link[k] for k in ("source", "label", "status")} for link in r["links"]],
        "link_to": [
            {"source": t["source"], "label": t["label"] + (f" ({t['target'][1]})" if t["target"] else "")}
            for t in r["link_to"]
        ]
        if kind != "questionnaire"
        else [],
        "ask": ask,
        "ask_day": formats.date_format(date.fromisoformat(ask), "DATE_FORMAT") if ask else "",
    }


def plan(request) -> dict:
    """The plan page for the API: suggestions to decide, what is current, what ended, and what the forms offer.
    Looking at the plan sets this week's amount once (ADR-0135) and ticks what was done in a linked service
    (ADR-0139)."""
    from planner.views import _names
    from sources import linked

    subject_id = request.user.subject_id
    today = timezone.localdate()
    tasks = list(Task.objects.filter(subject_id=subject_id).exclude(kind="package").order_by("-created_at"))
    links, targets = linked.links(subject_id), linked.targets(subject_id)
    for t in tasks:
        if t.status == ACTIVE:
            adapt.ensure_week(t, today)  # stage C (ADR-0135): this week's amount, once
            for day in sorted(linked.days_done(subject_id, links.get(str(t.uid), [])) - set(t.done_days)):
                when = date.fromisoformat(day)  # done in a linked service: ticked here too (ADR-0139)
                if t.start <= when <= min(t.end or when, today):
                    S.tick(t, when)
    names = _names(tasks)
    actions = _actions(subject_id)
    hevy = _hevy(subject_id) is not None
    rows = []
    for t in tasks:
        r = {**S.describe(t), "by": names.get(t.suggested_by, ""), "hevy": hevy}
        r["hevy_action"] = actions.get(str(r["uid"]))
        r["links"] = links.get(str(r["uid"]), [])
        r["link_to"] = [x for x in targets if x["source"] not in {link["source"] for link in r["links"]}]
        rows.append((r["status"], _shown(request, r, today)))
    offer = form_context(request.user)
    return {
        "suggested": [row for status, row in rows if status == SUGGESTED],
        "active": [row for status, row in rows if status == ACTIVE],
        "ended": [row for status, row in rows if status == ENDED],
        "moods": [{"key": key, "label": str(label)} for key, label in S.MOODS.items()],
        "measurable": [{"key": code, "label": str(name)} for code, name in offer["measurable"]],
        "instruments": [{"key": key, "label": str(name)} for key, name in offer["instruments"]],
        "weekdays": [{"key": n, "label": str(label)} for n, label in offer["weekdays"]],
        "today": offer["today"],
        "adapt_allowed": offer["adapt_allowed"],
        "adapt_bounds": list(offer["adapt_bounds"]),
    }


_PAGE = spa.shell("careplan", gettext_lazy("My plan"))


@login_required
def index(request):
    """The plan is a page of the app (ADR-0162). A form posted here, as pages that have not moved do, acts the
    same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _PAGE(request)
    post = request.POST
    package = post.get("action") in ("accept", "decline") and _is_package(request.user.subject_id, post.get("uid"))
    if not act(request, post):
        raise Http404
    return redirect("modules:index" if package else "careplan:index")  # packages: where the modules are (ADR-0058)


def _is_package(subject_id, uid) -> bool:
    try:
        return Task.objects.filter(subject_id=subject_id, uid=uuid.UUID(str(uid)), kind="package").exists()
    except ValueError:
        return False


index.spa_frame = "careplan"  # type: ignore[attr-defined]  # an address of the app (core.spa.routes)

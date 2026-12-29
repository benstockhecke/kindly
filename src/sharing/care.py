"""
The other side of sharing (ADR-0033): the people who share with me, and a
person's shared data. A professional account starts here; personal
accounts reach it as "shared with me". Guests with a link and access code
see the same person view without an account.
"""

from __future__ import annotations

from datetime import datetime

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import F, Max
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from core.rls import ensure_subject

from . import focus as focus_rules
from . import links, present
from .context import claim_shares, guest_viewing, viewing
from .domains import DOMAINS
from .models import LINK, MAX_CODE_ATTEMPTS, MAX_FOCUS, MAX_REASON, Share, ShareAccess, ShareRequest
from .views import ACCESS_RESOLUTION, _people, describe

GUEST_SESSION = "sharing_guest_links"


def _documents(share):
    """The documents shared with this account (ADR-0044); the database's
    rules decide which are readable."""
    from documents.models import Document

    if not (share.document_categories or share.documents):
        return []
    return list(Document.objects.filter(subject_id=share.subject_id).defer("content", "nonce", "key_box"))


@login_required
def document(request, pk, uid):
    """A shared document, decrypted for this request (ADR-0044)."""
    from documents.models import Document
    from documents.views import serve

    share = _received(request, pk)
    with viewing(share.subject_id):
        found = Document.objects.filter(subject_id=share.subject_id, uid=uid).first()
        if found is None:
            raise Http404
        response = serve(found, download=request.GET.get("download") == "1")
        _record_access(share.pk)
    return response


def _week(share):
    """The diary's weekly card (ADR-0042) when "wellbeing" is shared; urges
    only when that area is shared on its own. The database's rules decide
    what can be read; this only leaves out what was not shared."""
    if "mind" not in share.domains:
        return None
    from datetime import timedelta

    from mind.week import build

    # the last seven days, not the calendar week: no empty days still to come (AP9)
    return build(share.subject_id, timezone.localdate() - timedelta(days=6), with_urges="mind_urges" in share.domains)


def _meds(share):
    """The current medications when "medication" is shared with an account
    (ADR-0049); the database's rules decide what is readable."""
    if "medication" not in share.domains or share.kind != "account":
        return None
    from meds.service import overview

    return overview(share.subject_id)


def _last_look(share):
    """When this account last looked, an hour ago or earlier (the current
    visit is recorded only after the page is built)."""
    return ShareAccess.objects.filter(share_id=share.pk, viewed_at__lt=timezone.now() - ACCESS_RESOLUTION).aggregate(
        last=Max("viewed_at")
    )["last"]


def _since(share, since, viewer_subject_id):
    """Since the last look (ADR-0051): notes of the person, questionnaire
    scores and diary days (as far as shared), how the suggested tasks went.
    The database's rules decide what can be read."""
    from health.models import Concept, Observation

    from .notes import listed

    found = {"notes": listed([share.pk], since=since) if share.kind == "account" else []}
    day = timezone.localtime(since).date() if since else None
    from questionnaires.instruments import INSTRUMENTS, SAFETY_CONCEPT

    codes = [i.concept for i in INSTRUMENTS.values()] + ([SAFETY_CONCEPT] if "mind_urges" in share.domains else [])
    scores = Observation.objects.filter(subject_id=share.subject_id, concept_id__in=codes)
    if day:
        scores = scores.filter(day__gt=day)
    names = Concept.objects.in_bulk([r for r in scores.values_list("concept_id", flat=True).distinct()])
    found["scores"] = [
        {
            "name": names[r["concept_id"]].name if r["concept_id"] in names else r["concept_id"],
            "day": r["day"],
            "value": round(float(r["value"])),
        }
        for r in scores.order_by("-day").values("concept_id", "day", "value")[:12]
    ]
    if "mind" in share.domains:
        diary = Observation.objects.filter(subject_id=share.subject_id, concept_id="kindly:mind.mood")
        found["diary_days"] = diary.filter(day__gt=day).values("day").distinct().count() if day else None
    return found


def _lab(share, columns: int = 6):
    """Laboratory values over time (ADR-0051): one row per value, one column per day of a report, the latest
    days, with the reference range and a neutral mark (DR-12)."""
    if "lab" not in share.domains:
        return None
    from health.labtable import table

    return table(share.subject_id, columns)


def _meals(share):
    """The meals of the last week when nutrition is shared whole (ADR-0056);
    raw data of a limited area is never readable (ADR-0037)."""
    if "nutrition" not in share.domains or "nutrition" in share.limited_domains:
        return None
    from health.meals import days

    return days(share.subject_id, timezone.localdate()) or None


def _tasks(share, viewer_subject_id):
    from careplan.service import suggested_by
    from planner import suggest

    return suggested_by(share, viewer_subject_id) if suggest.allowed(share) else None


def _record_access(share_id) -> None:
    last = ShareAccess.objects.filter(share_id=share_id).aggregate(last=Max("viewed_at"))["last"]
    if last is None or timezone.now() - last > ACCESS_RESOLUTION:
        ShareAccess.objects.create(share_id=share_id)


FILTERS = ("new", "quiet", "ending", "unread")


@login_required
def index(request):
    """The people who share with me (ADR-0157, AP2): for a professional one list with the columns of the role, a
    search by name, sorting by name, the day of the data or my last look (never by a value, E7) and filters; the
    start page's overview is the same table, shortened."""
    if not request.user.accompanies and request.user.profiles.filter(account_type="relative").exists():
        return redirect("profile_switch")  # the mail's link, opened in one's own area (ADR-0154)
    if not _may_see(request.user):
        return redirect("care:waiting")
    ensure_subject(request.user.subject_id)
    claim_shares(request.user)
    now = timezone.now()
    shares = [
        s for s in Share.objects.filter(grantee_id=request.user.subject_id).order_by("-created_at") if s.is_active(now)
    ]
    people = _people([s.subject_id for s in shares])
    for s in shares:
        s.person = describe(people.get(s.subject_id))
        s.domain_labels = [
            _("%(area)s (chosen values only)") % {"area": DOMAINS.get(d, d)}
            if d in s.limited_domains
            else DOMAINS.get(d, d)
            for d in s.domains
        ]
    context = {"shares": shares}
    if request.user.is_professional:
        from . import dashboard
        from .models import Message

        entries = dashboard.people(request.user)
        q = (request.GET.get("q") or "").strip().lower()[:80]
        if q:
            entries = [e for e in entries if q in (e["person"].get("name") or e["share"].label or "").lower()]
        chosen = request.GET.get("filter") if request.GET.get("filter") in FILTERS else ""
        if chosen == "new":
            entries = [e for e in entries if now - e["share"].created_at < dashboard.SOON]
        elif chosen == "ending":
            entries = [e for e in entries if e["share"].valid_until and e["share"].valid_until - now < dashboard.SOON]
        elif chosen == "quiet":
            entries = [e for e in entries if e.get("quiet")]
        elif chosen == "unread":
            unread = set(
                Message.objects.filter(
                    share_id__in=[e["share"].pk for e in entries], sender=Message.PERSON, read_at__isnull=True
                ).values_list("share_id", flat=True)
            )
            entries = [e for e in entries if e["share"].pk in unread]
        how = request.GET.get("sort") if request.GET.get("sort") in ("name", "data", "look") else "name"
        looks = dashboard.last_looks([e["share"].pk for e in entries])
        entries = dashboard.sort(entries, how, looks)
        for e in entries:
            e["look"] = looks.get(e["share"].pk)
        context.update(
            table=dashboard.overview(request.user, entries),
            q=q,
            sort=how,
            filter=chosen,
            filters=[
                ("", _("All")),
                ("new", _("New")),
                ("quiet", _("Without new values")),
                ("ending", _("Ending soon")),
                ("unread", _("Unread messages")),
            ],
            sorts=[("name", _("Name")), ("data", _("Data until")), ("look", _("My last look"))],
        )
    return render(request, "sharing/care_index.html", context)


@login_required
def waiting(request):
    """A professional account before the administration approved it (ADR-0035)."""
    if not request.user.is_professional or request.user.professional_approved:
        return redirect("home")
    from django.conf import settings

    return render(
        request,
        "sharing/waiting.html",
        {"rejected": request.user.review == "rejected", "operator": settings.KINDLY_OPERATOR},
    )


def _may_see(user) -> bool:
    """Professionals only once approved (ADR-0035); relative accounts at once (ADR-0153)."""
    return user.accompanying_approved


def _received(request, pk) -> Share:
    if not _may_see(request.user):
        raise Http404
    share = Share.objects.filter(pk=pk, grantee_id=request.user.subject_id).first()
    if share is None or not share.is_active(timezone.now()):
        raise Http404
    return share


def _sections(role, shown, guest=False) -> list[str]:
    """The role's order of the "Overview" tab (ADR-0157, AP5), only what is there; the diary week at the end for
    roles that do not name it, as before."""
    have = {
        "since": not guest and shown.get("since") is not None,
        "focus": bool(shown.get("focus")),
        "diary_week": bool(shown.get("week")),
        "meds": not guest and shown.get("meds") is not None,
        "lab": bool(shown.get("lab")),
        "meals": bool(shown.get("meals")),
        "tasks": not guest and shown.get("tasks") is not None,
        "use_calendar": bool(shown.get("use_calendar")),
        "glucose": bool(shown.get("glucose")),
        "training_week": bool(shown.get("training_week")),
        "bp_points": bool(shown.get("bp_points")),
    }
    found = [k for k in role.sections if have.get(k)]
    if have["diary_week"] and "diary_week" not in found:
        found.append("diary_week")
    return found


@login_required
def person(request, pk):
    from planner import suggest

    from . import messages as talk
    from . import roles

    share = _received(request, pk)
    since = _last_look(share)
    role = roles.of(request.user, share)
    focus_since = None
    if "share" in role.days and request.GET.get("days") == "share":
        focus_since = timezone.localtime(share.created_at).date()  # since the share began (5.3)
    with viewing(share.subject_id):
        shown = present.view(
            share, share.subject_id, viewer=request.user, sections=role.sections, focus_since=focus_since
        )
        shown["since"] = _since(share, since, request.user.subject_id)
        shown["lab"] = _lab(share)
        shown["tasks"] = _tasks(share, request.user.subject_id)
        shown["meals"] = _meals(share)
        shown["week"] = _week(share)
        shown["documents"] = _documents(share)
        shown["meds"] = _meds(share)
        shown["suggestions"] = suggest.listed(share, request.user.subject_id) if suggest.allowed(share) else None
        if "glucose" in role.sections and "glucose" in share.domains:
            from core.medical import allowed

            if allowed("glucose", request.user.subject_id):  # behind KINDLY_GLUCOSE and the part (ADR-0145)
                from glucose.service import course

                found = course(share.subject_id, timezone.localdate(), 14)
                shown["glucose"] = found if any(r["mean"] is not None for r in found["rows"]) else None
        _record_access(share.pk)
    who = describe(_people([share.subject_id]).get(share.subject_id))
    pending = ShareRequest.objects.filter(share_id=share.pk).first()
    from careplan.views import form_context
    from core.modules import PACKAGES
    from planner.models import KINDS

    sections = _sections(role, shown)
    conversation = None
    if talk.possible(share):  # "write a message" where messages are possible (AP5.2)
        conversation = talk.conversations([share], talk.Message.GRANTEE)[0]
    paused = [DOMAINS.get(d, d) for d in share.paused_domains]
    tabs = [("overview", _("Overview"), "house"), ("values", _("Values"), "heart-pulse")]
    if (shown.get("meds") is not None and "meds" not in sections) or shown.get("documents"):
        tabs.append(("records", _("Medications and documents"), "pill"))
    if shown.get("suggestions") is not None:
        tabs.append(("plan", _("Plan and suggestions"), "list-checks"))
    tab = request.GET.get("tab") if request.GET.get("tab") in {t[0] for t in tabs} else "overview"
    from .roles import relation_named_differently

    return render(
        request,
        "sharing/person.html",
        {
            "name_relation": relation_named_differently(request.user, share),
            "role": role,
            "sections": sections,
            "conversation": conversation,
            "focus_since": focus_since,
            "paused": paused,
            "packages": PACKAGES.values(),
            "tabs": tabs,
            "tab": tab,
            "share": share,
            "who": who,
            "shown": shown,
            "guest": False,
            "pending": pending,
            "kinds": KINDS,
            "form_day": timezone.localdate(),
            "since": since,
            # Z5: own active training plans can be replaced by a changed one
            "replaceable": [t for t in shown.get("tasks") or [] if t["kind"] == "training" and t["status"] == "active"],
            **form_context(request.user),
        },
    )


@login_required
@require_POST
def suggest_task(request, pk):
    """A task for the person's plan, or withdrawing one that waits (ADR-0051)."""
    from careplan import service

    share = _received(request, pk)
    with viewing(share.subject_id):
        if request.POST.get("action") == "withdraw":
            if service.withdraw(share, request.user.subject_id, request.POST.get("uid")):
                messages.success(request, _("The suggestion has been withdrawn."))
        else:
            error = service.suggest(share, request.user.subject_id, request.POST)
            if error:
                messages.error(request, error)
            else:
                messages.success(request, _("Suggested. The person decides whether to take it into their plan."))
    return redirect(f"{reverse('care:person', args=[share.pk])}?tab=plan#plan")


@login_required
@require_POST
def suggest_plan(request, pk):
    """A suggestion for the person's calendar, or withdrawing one that still
    waits (ADR-0046). The database's rules decide what is possible."""
    from planner import suggest

    share = _received(request, pk)
    with viewing(share.subject_id):
        if request.POST.get("action") == "withdraw":
            if suggest.withdraw(share, request.user.subject_id, request.POST.get("uid")):
                messages.success(request, _("The suggestion has been withdrawn."))
        else:
            error = suggest.add(share, request.user.subject_id, request.POST)
            if error:
                messages.error(request, error)
            else:
                messages.success(request, _("Suggested. The person decides whether to take it into their calendar."))
    return redirect(f"{reverse('care:person', args=[share.pk])}?tab=plan#plan")


def _focus_rows(post) -> list[tuple[str, str]]:
    return [(post.get(f"code_{n}"), post.get(f"reason_{n}")) for n in range(MAX_FOCUS)]


def _edit_focus(rows: list[dict], post, known) -> list[dict]:
    """The editor without JavaScript (AP7): move a value up or down, remove it, add one (from the list or a
    suggestion of the role); the page is shown again, nothing is sent yet."""
    act = post.get("act") or ""
    what, _sep, number = act.partition("-")
    rows = [r for r in rows if r["code"]]
    if what in ("up", "down", "remove") and number.isdigit() and int(number) < len(rows):
        n = int(number)
        if what == "remove":
            rows.pop(n)
        elif what == "up" and n > 0:
            rows[n - 1], rows[n] = rows[n], rows[n - 1]
        elif what == "down" and n < len(rows) - 1:
            rows[n + 1], rows[n] = rows[n], rows[n + 1]
    added = post.get("suggest") or (post.get("add_code") if what == "add" else "")
    if added in known and added not in {r["code"] for r in rows} and len(rows) < MAX_FOCUS:
        rows.append({"code": added, "reason": ""})
    return rows


@login_required
def focus_request(request, pk):
    """A professional composes their focus for this person and asks for it (ADR-0036): values in order, each with
    a reason. One list with the chosen values and one way to add a value (AP7), not a dozen full lists."""
    share = _received(request, pk)
    if not request.user.is_professional:
        raise Http404
    known = focus_rules.concepts()
    pending = ShareRequest.objects.filter(share_id=share.pk).first()
    errors = []
    from .profiles import profile, profile_key

    suggested = profile(profile_key(share, request.user))[1]
    if request.method == "POST":
        rows = [{"code": (c or "").strip(), "reason": r or ""} for c, r in _focus_rows(request.POST)]
        if (request.POST.get("act") or "send") == "send" and not request.POST.get("suggest"):
            chosen, errors = focus_rules.clean([(r["code"], r["reason"]) for r in rows], known, share)
            if not errors:
                if pending is None:
                    ShareRequest.objects.create(share_id=share.pk, focus=chosen)
                else:
                    pending.focus = chosen
                    pending.save(update_fields=["focus", "created_at"])
                messages.success(request, _("Your request was sent. The person decides on each value."))
                return redirect("care:person", share.pk)
            start = [r for r in rows if r["code"]]
        else:
            start = _edit_focus(rows, request.POST, known)
    else:
        current = (
            (pending.focus if pending else None)
            or share.focus
            or [
                # only what is shared already (FA-01): a value of another area would need a reason and is
                # offered below as a suggestion, never chosen in advance
                {"code": c, "reason": ""}
                for c in suggested
                if c in known and focus_rules.covered(known[c], share)
            ]
        )
        start = [dict(r) for r in current if r.get("code") in known]
    chosen_codes = {r["code"] for r in start}
    suggestions = [known[c] for c in suggested if c in known and c not in chosen_codes]
    for row in start:
        concept = known.get(row["code"])
        row["name"] = concept.name if concept else row["code"]
        row["open"] = concept is not None and not focus_rules.covered(concept, share)
        row["area"] = DOMAINS.get(focus_rules.area(concept), "") if concept else ""
    who = describe(_people([share.subject_id]).get(share.subject_id))
    return render(
        request,
        "sharing/focus_request.html",
        {
            "share": share,
            "who": who,
            "rows": start,
            "choices": focus_rules.choices(known, share, exclude=chosen_codes),
            "errors": errors,
            "pending": pending,
            "max_reason": MAX_REASON,
            "full": len(start) >= MAX_FOCUS,
            "areas": [DOMAINS.get(d, d) for d in share.domains],
            "suggestions": suggestions,
            "suggestions_open": [c.code for c in suggestions if not focus_rules.covered(c, share)],
        },
    )


@login_required
@require_POST
def focus_withdraw(request, pk):
    share = _received(request, pk)
    if ShareRequest.objects.filter(share_id=share.pk).delete()[0]:
        messages.success(request, _("Your request was withdrawn."))
    return redirect("care:person", share.pk)


@login_required
def export(request, pk):
    share = _received(request, pk)
    if "export" not in share.items:
        raise Http404
    with viewing(share.subject_id):
        text = present.csv_export(share.subject_id)
    return _csv(text)


def _csv(text: str) -> HttpResponse:
    # with a byte order mark: Excel then reads the umlauts as UTF-8 (I18N)
    response = HttpResponse("\ufeff" + text, content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="kindly-shared-{timezone.localdate().isoformat()}.csv"'
    response["Cache-Control"] = "no-store"
    return response


@login_required
@require_POST
def end_received(request, pk):
    updated = Share.objects.filter(pk=pk, grantee_id=request.user.subject_id, revoked_at__isnull=True).update(
        revoked_at=timezone.now()
    )
    if updated:
        messages.success(request, _("You no longer receive this share."))
    return redirect("care:index")


# --- Guests with a link (no account) ---------------------------------------------------------------


class CodeForm(forms.Form):
    code = forms.CharField(
        label=gettext_lazy("Access code"),
        max_length=20,
        help_text=gettext_lazy("The person who shared the link gives it to you separately."),
    )


def _link(token: str):
    """The share of a link token, or None (unknown, ended, expired, locked)."""
    digest = links.token_hash(token)
    with guest_viewing(digest):
        share = Share.objects.filter(kind=LINK, token_hash=digest).first()
    if share is None or not share.is_active(timezone.now()):
        return digest, None
    return digest, share


def enter(request, token):
    digest, share = _link(token)
    if share is None:
        return render(request, "sharing/guest_closed.html", status=404)
    if _guest_allowed(request, digest, share):
        return redirect("guest:view", token)
    form = CodeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if links.code_is_right(form.cleaned_data["code"], share.code_hash):
            allowed = request.session.get(GUEST_SESSION, {})
            allowed[digest] = share.valid_until.isoformat()
            request.session[GUEST_SESSION] = allowed
            request.session.cycle_key()
            return redirect("guest:view", token)
        with guest_viewing(digest):
            Share.objects.filter(pk=share.pk).update(failed_attempts=F("failed_attempts") + 1)
        left = MAX_CODE_ATTEMPTS - share.failed_attempts - 1
        if left <= 0:
            return render(request, "sharing/guest_closed.html", status=404)
        form.add_error("code", _("This code is not right."))
    return render(request, "sharing/guest_enter.html", {"form": form, "share": share})


def _guest_allowed(request, digest: str, share) -> bool:
    until = request.session.get(GUEST_SESSION, {}).get(digest)
    return bool(until) and datetime.fromisoformat(until) > timezone.now()


def guest_view(request, token):
    digest, share = _link(token)
    if share is None:
        return render(request, "sharing/guest_closed.html", status=404)
    if not _guest_allowed(request, digest, share):
        return redirect("guest:enter", token)
    from . import roles

    role = roles.of(None, share)
    with guest_viewing(digest, share.pk, share.subject_id):
        shown = present.view(share, share.subject_id, sections=role.sections)
        shown["week"] = _week(share)
        _record_access(share.pk)
    who = describe(_people([share.subject_id]).get(share.subject_id))
    # the same tabs as the account view (5.14)
    tabs = [("overview", _("Overview"), "house"), ("values", _("Values"), "heart-pulse")]
    tab = request.GET.get("tab") if request.GET.get("tab") in {t[0] for t in tabs} else "overview"
    return render(
        request,
        "sharing/person.html",
        {
            "share": share,
            "who": who,
            "shown": shown,
            "guest": True,
            "tab": tab,
            "tabs": tabs,
            "name_relation": True,
            "role": role,
            "sections": _sections(role, shown, guest=True),
            "token": token,
        },
    )


def guest_export(request, token):
    digest, share = _link(token)
    if share is None or not _guest_allowed(request, digest, share) or "export" not in share.items:
        raise Http404
    with guest_viewing(digest, share.pk, share.subject_id):
        text = present.csv_export(share.subject_id)
    return _csv(text)


@login_required
@require_POST
def act(request, pk):
    """Switch into the kindly of the person who allowed it (ADR-0057)."""
    from . import proxy

    if not request.user.is_relative:  # only a relative account acts for a person (ADR-0153)
        raise Http404
    share = _received(request, pk)
    if "proxy" not in (share.items or []) or share.kind != "account":
        raise Http404
    proxy.start(request, share)
    return redirect("home")


@login_required
@require_POST
def act_end(request):
    from . import proxy

    return proxy.end(request)


@login_required
def packages(request):
    """What the packages of modules contain, for professionals (ADR-0058):
    what a person gets when they take one."""
    from core.modules import MODULES, PACKAGES

    if not request.user.is_professional:
        raise Http404
    return render(
        request,
        "sharing/packages.html",
        {"packages": [{"p": p, "modules": [MODULES[k] for k in p.modules]} for p in PACKAGES.values()]},
    )

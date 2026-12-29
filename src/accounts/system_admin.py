"""
Pages of the administration added with ADR-0151:

* **System** (every administration account): release, backups, certificate, space, consent, and the deadlines
  (entered with ``accounts.change_deadline``).
* **Data sources** (``sources.view_schedule``): per source how many persons have it connected (weekly sums), how
  fetching went in the last 24 hours, the last success; pausing and resuming a source for everybody
  (``sources.pause_source``).
* **Mails** (``accounts.preview_mail``): every mail kindly sends, as the informal and the formal form, with
  invented example values; a test mail to one's own address.
* **Privacy** (``accounts.view_datarequest`` / ``accounts.view_breach``): requests under the GDPR that came by mail,
  letter or phone, with their deadline; the register of data breaches with the 72 hours.
* **Notes on an account** (``accounts.add_accountnote``).

Every change is in the change history and so in the audit log (ADR-0148).
"""

from __future__ import annotations

from datetime import timedelta

from allauth.account.decorators import reauthentication_required
from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.admin.models import ADDITION, CHANGE, DELETION
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Max
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone, translation
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy, ngettext
from django.views.decorators.http import require_POST

from core.administration import administration, confirm_step, confirmed, history, tabs

from . import system
from .models import AccountNote, Breach, DataRequest, Deadline, User

# --- System ----------------------------------------------------------------------------------------------------------


class DeadlineForm(forms.ModelForm):
    class Meta:
        model = Deadline
        fields = ["name", "due", "warn_days", "note"]
        widgets = {"due": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}
        help_texts = {
            "name": gettext_lazy("e.g. Microsoft client secret, the domain, the mail server's contract"),
            "note": gettext_lazy("Where to renew it and what to change afterwards; never a secret."),
        }


@administration()
def system_page(request):
    return render(
        request,
        "administration/system.html",
        {
            "release": system.release(),
            "backups": system.backups(),
            "certificate": system.certificate(),
            "space": system.space(),
            "deadlines": system.deadlines(),
            "consent": system.consent(),
            "worker": system.worker_status(),
            "can_change": request.user.has_perm("accounts.change_deadline"),
            "tls_checked": bool(settings.KINDLY_TLS_CHECK),
        },
    )


@administration("accounts.change_deadline")
def deadline_save(request, pk=None):
    """A deadline, new or changed, on a page of its own (ADR-0152, AP4)."""
    deadline = get_object_or_404(Deadline, pk=pk) if pk else None
    if request.method == "POST" and request.POST.get("delete") and deadline is not None:
        history(request, deadline, DELETION, "deadline deleted")
        deadline.delete()
        messages.success(request, _("The deadline has been deleted."))
        return redirect(f"{_url('administration:system')}#deadlines")
    form = DeadlineForm(request.POST or None, instance=deadline)
    if request.method == "POST" and form.is_valid():
        saved = form.save()
        history(request, saved, CHANGE if deadline else ADDITION, "deadline saved")
        messages.success(request, _("The deadline has been saved."))
        return redirect(f"{_url('administration:system')}#deadlines")
    return render(
        request,
        "administration/deadline.html",
        {"form": form, "editing": deadline},
        status=400 if request.method == "POST" else 200,
    )


def _url(name, *args):
    from django.urls import reverse

    return reverse(name, args=args)


# --- Data sources ----------------------------------------------------------------------------------------------------


def source_rows(now=None) -> list[dict]:
    """One row per source kindly fetches by itself: connections (the last weekly sums), runs in the last 24 hours
    from the operations log, the last success, paused or not. Nothing about a person."""
    from core.models import OpsEvent
    from core.usage import summary
    from sources import registry
    from sources.pause import paused

    now = now or timezone.now()
    sums = summary(weeks=2)
    stopped = paused()
    day = OpsEvent.objects.filter(kind__in=["sync", "verify"], at__gte=now - timedelta(hours=24))
    runs = {}
    for name, status, n in day.values_list("name", "status").annotate(n=Count("id")):
        source = name.split("/", 1)[0]
        entry = runs.setdefault(source, {"ok": 0, "failed": 0})
        entry["ok" if status == "ok" else "failed"] += n
    last_ok = {}
    for name, at in (
        OpsEvent.objects.filter(kind="sync", status="ok")
        .values_list("name")
        .annotate(at=Max("at"))
        .values_list("name", "at")
    ):
        source = name.split("/", 1)[0]
        last_ok[source] = max(at, last_ok.get(source, at))
    errors = {}
    for name, code, n in (
        day.filter(status="failed").exclude(code="").values_list("name", "code").annotate(n=Count("id")).order_by("-n")
    ):
        errors.setdefault(name.split("/", 1)[0], []).append({"code": code, "count": n})
    from sources.adapters import FileSource
    from sources.sync import choose_strategy

    rows = []
    for adapter in registry.all_adapters():
        if isinstance(adapter, FileSource) or not (
            getattr(adapter, "writes", False)
            or any(choose_strategy(t.capabilities) for t in adapter.data_types.values())
        ):
            continue  # files are uploaded, own entries typed: nothing is asked of a service
        key = adapter.source
        done = runs.get(key, {"ok": 0, "failed": 0})
        total = done["ok"] + done["failed"]
        rows.append(
            {
                "key": key,
                "label": adapter.label,
                "connections": sums["connections"].get(key, 0),
                "attention": sums["connections_attention"].get(key, 0),
                "ok": done["ok"],
                "failed": done["failed"],
                "failed_share": round(done["failed"] * 100 / total) if total else None,
                "last_ok": last_ok.get(key),
                "errors": errors.get(key, [])[:3],
                "paused": stopped.get(key),
            }
        )
    rows.sort(key=lambda r: (r["paused"] is None, -(r["failed"] or 0), -r["connections"], str(r["label"])))
    return rows


@administration("sources.view_schedule")
def sources_page(request):
    """The data sources with their schedule (ADR-0152, AP4.7): the interval of each service in the table."""
    from core.usage import summary
    from sources.models import Schedule

    from .administration import fetched_sources

    rows = source_rows()
    current = Schedule.objects.filter(pk=1).first()
    every = current.sync_minutes if current else settings.KINDLY_SYNC_INTERVAL_MINUTES
    own = (current.source_minutes or {}) if current else {}
    fetched = {a.source for a in fetched_sources()}
    for r in rows:
        r["fetched"] = r["key"] in fetched
        r["own_minutes"] = own.get(r["key"])
    return render(
        request,
        "administration/sources.html",
        {
            "rows": rows,
            "week": summary(weeks=2)["connections_week"],
            "every": every,
            "analysis_hour": current.analysis_hour if current else 5,
            "can_pause": request.user.has_perm("sources.pause_source"),
            "can_change": request.user.has_perm("sources.change_schedule"),
        },
    )


@administration("sources.pause_source")
@require_POST
@reauthentication_required  # stops fetching for everybody who uses the source
def source_pause(request, source):
    from sources import registry
    from sources.adapters import FileSource
    from sources.models import Schedule
    from sources.pause import pause, resume

    try:
        adapter = registry.get(source)
    except registry.UnknownSource:
        raise Http404 from None
    from sources.sync import choose_strategy

    if isinstance(adapter, FileSource) or not (
        getattr(adapter, "writes", False) or any(choose_strategy(t.capabilities) for t in adapter.data_types.values())
    ):
        raise Http404  # nothing is asked of a service there
    if request.POST.get("resume"):
        resume(source)
        text, done = f"source {source} resumed", _("%(name)s goes on.") % {"name": adapter.label}
    else:
        if not confirmed(request, adapter.label):
            n = next((r["connections"] for r in source_rows() if r["key"] == source), 0)
            return confirm_step(
                request,
                title=_("Pause %(name)s for everybody") % {"name": adapter.label},
                word=adapter.label,
                back=_url("administration:sources"),
                button=_("Pause %(name)s for everybody") % {"name": adapter.label},
                what=_(
                    "Nothing is asked of %(name)s until you resume it: no fetching, no new "
                    "connection, nothing written into it. Connections and data stay."
                )
                % {"name": adapter.label},
                whom=ngettext(
                    "%(n)d connected account (last weekly count); they see that it is paused.",
                    "%(n)d connected accounts (last weekly count); they see that it is paused.",
                    n,
                )
                % {"n": n},
                ask=[("note", _("Why (for the administration; no personal data)"))],
            )
        note = request.POST.get("note", "").strip()[:200]
        pause(source, note)
        text = f"source {source} paused" + (f": {note}" if note else "")
        done = _("%(name)s is paused for everybody. Nothing is asked of it until you resume it.") % {
            "name": adapter.label
        }
    row = Schedule.objects.filter(pk=1).first()
    if row is not None:
        history(request, row, CHANGE, text)
    messages.success(request, done)
    return redirect("administration:sources")


# --- Access to services (ADR-0175) -----------------------------------------------------------------------------------


@administration("sources.view_servicekey")
def service_keys(request):
    """Keys and settings of the services kindly uses: set here, a secret only for the worker."""
    from sources import keys

    if request.method == "POST":
        return _service_key_save(request)
    return render(
        request,
        "administration/keys.html",
        {"rows": keys.shown(), "can_change": request.user.has_perm("sources.change_servicekey")},
    )


@administration("sources.change_servicekey")
@reauthentication_required  # a key opens a service for everybody
def _service_key_save(request):
    from django.contrib.admin.models import LogEntry

    from sources import keys
    from sources.models import ServiceKey

    name = request.POST.get("name", "")
    if name not in keys.BY_NAME:
        raise Http404
    key = keys.BY_NAME[name]
    text = "" if request.POST.get("remove") else request.POST.get("text", "")
    if not text.strip() and not request.POST.get("remove"):
        messages.info(request, _("Nothing entered, nothing changed."))
        return redirect("administration:service_keys")
    removing = not text.strip()

    def logged(message: str) -> None:  # the change history (ADR-0148), never the secret
        row = ServiceKey.objects.filter(name=name).only("id", "name")
        if row.exists():
            LogEntry.objects.log_actions(request.user.pk, row, CHANGE, change_message=message, single_object=True)

    if removing:
        logged(f"service key {name} removed")
        keys.store(name, "")
        done = _("%(service)s: %(label)s removed here; the server's file counts again.") % {
            "service": key.service,
            "label": key.label,
        }
    else:
        keys.store(name, text)
        logged(f"service key {name} set")
        done = _("%(service)s: %(label)s saved.") % {"service": key.service, "label": key.label}
    messages.success(request, done)
    return redirect("administration:service_keys")


# --- Mails -----------------------------------------------------------------------------------------------------------

EXAMPLE = "https://example.invalid/"


def _mails():
    """Every mail kindly sends: key -> (name, subject template, body template, example values). The values are
    invented; nothing comes from an account."""
    return {
        "invitation": (
            _("Invitation"),
            "accounts/email/invitation_subject.txt",
            "accounts/email/invitation_message.txt",
            {"invitation_url": EXAMPLE + "invitation/…"},
        ),
        "share_invitation": (
            _("Invitation by a person who shares"),
            "accounts/email/share_invitation_subject.txt",
            "accounts/email/share_invitation_message.txt",
            {
                "invitation_url": EXAMPLE + "invitation/…",
                "sharer": "Alex Beispiel",
                "relation": _("Friend"),
                "professional": False,
            },
        ),
        "share_invitation_pro": (
            _("Invitation of a professional by a person who shares"),
            "accounts/email/share_invitation_subject.txt",
            "accounts/email/share_invitation_message.txt",
            {
                "invitation_url": EXAMPLE + "invitation/…",
                "sharer": "Alex Beispiel",
                "relation": _("Doctor"),
                "professional": True,
            },
        ),
        "share_notice": (
            _("Somebody shares with an existing account"),
            "accounts/email/share_notice_subject.txt",
            "accounts/email/share_notice_message.txt",
            {"sharer": "Alex Beispiel", "url": EXAMPLE},
        ),
        "password_reset": (
            _("Link for a new password"),
            "account/email/password_reset_key_subject.txt",
            "account/email/password_reset_key_message.txt",
            {"password_reset_url": EXAMPLE + "password/reset/…"},
        ),
        "unknown_account": (
            _("Password asked for an unknown address"),
            "account/email/unknown_account_subject.txt",
            "account/email/unknown_account_message.txt",
            {"email": "name@example.invalid"},
        ),
        "professional_approved": (
            _("Professional account approved"),
            "accounts/email/professional_approved_subject.txt",
            "accounts/email/professional_approved_message.txt",
            {"url": EXAMPLE},
        ),
        "export_ready": (
            _("Data export ready"),
            "accounts/email/export_ready_subject.txt",
            "accounts/email/export_ready_message.txt",
            {"url": EXAMPLE + "export/", "days": 7},
        ),
        "reminder": (
            _("Reminder"),
            "reminders/email/due_subject.txt",
            "reminders/email/due_message.txt",
            {"url": EXAMPLE},
        ),
        "message": (
            _("New message"),
            "sharing/email/message_subject.txt",
            "sharing/email/message_body.txt",
            {"url": EXAMPLE},
        ),
        "waitlist": (
            _("Waiting list: confirm the address"),
            "public/email/waitlist_subject.txt",
            "public/email/waitlist_message.txt",
            {"confirm": EXAMPLE + "waitlist/confirm/…", "leave": EXAMPLE + "waitlist/leave/…"},
        ),
    }


def render_mail(key: str, formal: bool) -> dict:
    from django.template.loader import render_to_string

    from core import brand
    from core.address import FORMAL

    name, subject, body, values = _mails()[key]
    context = {"brand": brand.name(), **values}
    with translation.override(FORMAL if formal else settings.LANGUAGE_CODE):
        return {
            "subject": " ".join(render_to_string(subject, context).split()),
            "body": render_to_string(body, context).strip(),
        }


@administration("accounts.preview_mail")
def mails(request):
    found = _mails()
    key = request.GET.get("mail", "")
    formal = request.GET.get("form") == "sie"
    shown = None
    if key in found:
        shown = {"key": key, "name": found[key][0], "formal": formal, **render_mail(key, formal)}
    return render(
        request,
        "administration/mails.html",
        {
            "mails": [(k, v[0]) for k, v in found.items()],
            "shown": shown,
        },
    )


@administration("accounts.preview_mail")
@require_POST
def test_mail(request):
    """A test mail to the address of the account that asks, and only there: so this right reaches nobody else."""
    from django.core.mail import send_mail
    from django.template.loader import render_to_string

    from core import brand

    context = {"brand": brand.name(), "at": timezone.localtime()}
    try:
        send_mail(
            render_to_string("administration/email/test_subject.txt", context).strip(),
            render_to_string("administration/email/test_message.txt", context),
            settings.DEFAULT_FROM_EMAIL,
            [request.user.email],
        )
    except Exception as exc:  # noqa: BLE001 - shown, not raised: this page is for finding out exactly that
        messages.error(request, _("The mail server did not take the mail (%(error)s).") % {"error": type(exc).__name__})
    else:
        messages.success(
            request,
            _(
                "The test mail went to %(address)s. If it does not arrive within a few minutes, "
                "look at the mails in the operations log."
            )
            % {"address": request.user.email},
        )
    return redirect("administration:mails")


# --- Privacy ---------------------------------------------------------------------------------------------------------


class DataRequestForm(forms.ModelForm):
    account = forms.EmailField(
        label=gettext_lazy("Address of the account"),
        required=False,
        help_text=gettext_lazy("If the person has an account; leave empty otherwise."),
    )

    class Meta:
        model = DataRequest
        fields = ["kind", "received", "channel", "requester", "identity_checked", "status", "done_on", "note"]
        widgets = {
            "received": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "done_on": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "note": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk and self.instance.user_id:
            self.fields["account"].initial = self.instance.user.email
        self.fields["kind"].choices = DataRequest.Kind.choices  # no empty entry: the kind is always known
        if not self.instance.pk:
            self.fields["kind"].initial = DataRequest.Kind.ACCESS
            self.fields["received"].initial = timezone.localdate()
        self.order_fields(
            ["kind", "received", "channel", "account", "requester", "identity_checked", "status", "done_on", "note"]
        )

    def clean_account(self):
        address = self.cleaned_data.get("account", "").strip()
        if not address:
            return None
        found = User.objects.filter(email__iexact=address).first()
        if found is None:
            raise forms.ValidationError(_("There is no account with this address."))
        return found

    def clean(self):
        data = super().clean()
        if data.get("status") in (DataRequest.Status.DONE, DataRequest.Status.REFUSED) and not data.get("done_on"):
            self.add_error("done_on", _("When was it answered?"))
        if not data.get("account") and not data.get("requester"):
            self.add_error("requester", _("Give the account or who asks."))
        return data

    def save(self, commit=True):
        self.instance.user = self.cleaned_data.get("account")
        return super().save(commit)


class BreachForm(forms.ModelForm):
    class Meta:
        model = Breach
        fields = [
            "noticed_at",
            "what",
            "data",
            "affected",
            "risk",
            "reasons",
            "measures",
            "reported_at",
            "informed_at",
            "closed",
        ]
        widgets = {
            f: forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")
            for f in ("noticed_at", "reported_at", "informed_at")
        } | {f: forms.Textarea(attrs={"rows": 3}) for f in ("what", "reasons", "measures")}

    def clean(self):
        data = super().clean()
        if data.get("risk") == Breach.Risk.UNLIKELY and not data.get("reasons"):
            self.add_error("reasons", _("Note why a risk is unlikely: the authority may ask (Art. 33 (5))."))
        if data.get("risk") == Breach.Risk.HIGH and data.get("closed") and not data.get("informed_at"):
            self.add_error("informed_at", _("With a high risk the persons concerned have to be told (Art. 34)."))
        if (
            data.get("risk") in (Breach.Risk.RISK, Breach.Risk.HIGH)
            and data.get("closed")
            and not data.get("reported_at")
        ):
            self.add_error("reported_at", _("Report it to the authority before closing it, or note why not."))
        return data


@administration()
def privacy(request):
    user = request.user
    if not (user.has_perm("accounts.view_datarequest") or user.has_perm("accounts.view_breach")):
        raise PermissionDenied
    today, now = timezone.localdate(), timezone.now()
    requests = []
    if user.has_perm("accounts.view_datarequest"):
        show = request.GET.get("show", "open")
        found = DataRequest.objects.select_related("user")
        if show != "all":
            found = found.filter(status__in=[DataRequest.Status.OPEN, DataRequest.Status.EXTENDED])
        for r in found[:200]:
            open_ = r.status in (DataRequest.Status.OPEN, DataRequest.Status.EXTENDED)
            requests.append({"r": r, "due": r.due, "left": (r.due - today).days if open_ else None})
    breaches = []
    if user.has_perm("accounts.view_breach"):
        for b in Breach.objects.all()[:100]:
            hours = (b.report_by - now).total_seconds() / 3600
            breaches.append(
                {
                    "b": b,
                    "hours_left": hours
                    if not b.reported_at and b.risk != Breach.Risk.UNLIKELY and not b.closed
                    else None,
                }
            )
    counts = system.privacy()
    show = "all" if request.GET.get("show") == "all" else "open"
    return render(
        request,
        "administration/privacy.html",
        {
            "requests": requests,
            "breaches": breaches,
            "show": show,
            "counts": counts,
            "tabs": tabs(
                request,
                "show",
                [
                    ("open", _("open"), counts["open"]),
                    ("all", _("All, also answered ones"), DataRequest.objects.count()),
                ],
                show,
            ),
        },
    )


def _edit(request, model, form_class, pk, template, view_perm, change_perm, word):
    item = get_object_or_404(model, pk=pk) if pk else None
    if not request.user.has_perm(view_perm):
        raise PermissionDenied
    can_change = request.user.has_perm(change_perm)
    if request.method == "POST":
        if not can_change:
            raise PermissionDenied
        form = form_class(request.POST, instance=item)
        if form.is_valid():
            saved = form.save()
            history(request, saved, CHANGE if item else ADDITION, f"{word} saved")
            messages.success(request, _("Saved."))
            return redirect("administration:privacy")
    else:
        form = form_class(instance=item)
    if not can_change:
        for field in form.fields.values():
            field.disabled = True
    if item is not None:
        from .audit_log import viewed

        viewed(request, f"{word}:{item.pk}")
    return render(request, template, {"form": form, "item": item, "can_change": can_change})


@administration()
@reauthentication_required
def data_request_edit(request, pk=None):
    if pk is None and not request.user.has_perm("accounts.change_datarequest"):
        raise PermissionDenied
    return _edit(
        request,
        DataRequest,
        DataRequestForm,
        pk,
        "administration/data_request.html",
        "accounts.view_datarequest",
        "accounts.change_datarequest",
        "datarequest",
    )


@administration()
@reauthentication_required
def breach_edit(request, pk=None):
    if pk is None and not request.user.has_perm("accounts.change_breach"):
        raise PermissionDenied
    return _edit(
        request,
        Breach,
        BreachForm,
        pk,
        "administration/breach.html",
        "accounts.view_breach",
        "accounts.change_breach",
        "breach",
    )


# --- Notes on an account ---------------------------------------------------------------------------------------------


@administration("accounts.add_accountnote")
@require_POST
def account_note(request, pk):
    from .administration import out_of_reach

    person = get_object_or_404(User, pk=pk)
    if out_of_reach(request.user, person):  # administration accounts only by owners (ADR-0141, E2)
        raise PermissionDenied
    text = " ".join(request.POST.get("text", "").split())[:500]
    if not text:
        messages.error(request, _("The note is empty."))
        return redirect("administration:user", pk)
    AccountNote.objects.create(user=person, author_id=request.user.pk, author=request.user.email, text=text)
    history(request, person, CHANGE, "note added")
    messages.success(request, _("The note has been added."))
    return redirect(f"{_url('administration:user', pk)}#notes")

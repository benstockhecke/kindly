"""
Pages for data sources: overview with sync status, connect, disconnect.

Runs in the web process as ``kindly_web``. The user context for Row-Level
Security is set by core.middleware, so every query only sees the signed-in
user's rows. Credentials are encrypted here with the worker's public key and
can never be read back by this process (ADR-0006).

Connecting and disconnecting require a fresh login (allauth
reauthentication, acceptance criterion 6).
"""

import secrets

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.db import transaction
from django.db.models import Count
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext
from django.views.decorators.csrf import csrf_exempt, csrf_protect
from django.views.decorators.http import require_POST

from core import contributions, reauth, signals, spa
from core.reauth import reauthentication_required
from core.rls import ensure_subject
from core.routers import DATABASE

from . import crypto, modules, places, problems, registry, write_settings
from .adapters import Adapter, FileSource
from .models import (
    Blob,
    FileUpload,
    ImportRun,
    RawFile,
    RawRecord,
    SourceConnection,
    SourceCredential,
    SourceDevice,
    SyncState,
)
from .sync import sync_interval
from .uploads import FIELD, DiscardingUploadHandler, EncryptingUploadHandler, ReceivedUpload

DEPTH_CHOICES = [
    (90, _("3 months")),
    (180, _("6 months")),
    (365, _("12 months")),
    (730, _("24 months")),
]


def adapter_or_404(source: str) -> Adapter:
    try:
        adapter = registry.get(source)
    except registry.UnknownSource:
        raise Http404 from None
    if not adapter.listed:
        raise Http404
    return adapter


def connection_or_none(source: str) -> SourceConnection | None:
    return SourceConnection.objects.filter(source=source).first()


def _row(
    adapter: Adapter, conn: SourceConnection | None, credential_since=None, full: bool = True, known: dict | None = None
) -> dict:
    """What the pages show about one source module. ``full``: also what only
    its own page needs (runs, uploads, data types). ``known``: what the
    overview read once for all sources (states, devices, sources with kept
    data), so it needs no queries per source (DA-10)."""
    states = []
    if conn is not None:
        labels = {name: dt.label for name, dt in adapter.data_types.items()}
        found = (
            known["states"].get(conn.pk, [])
            if known
            else SyncState.objects.filter(connection=conn).order_by("data_type")
        )
        states = [{"state": s, "label": labels.get(s.data_type, s.data_type)} for s in found]
    file_source = isinstance(adapter, FileSource)
    if known:
        devices = known["devices"].get(conn.pk, []) if conn and file_source else []
    else:
        devices = (
            list(SourceDevice.objects.filter(connection=conn).order_by("created_at")) if conn and file_source else []
        )
    row = {
        "adapter": adapter,
        "connection": conn,
        "credential_since": credential_since,
        "states": states,
        "is_file_source": file_source,
        "devices": devices,
        "problems": problems.current(states, conn),
        "logo": modules.logo(adapter.source),
        "initials": modules.initials(adapter.label),
        "icon": modules.icon(adapter.source),
        "interval": _interval_text(sync_interval(adapter.source))
        if conn is not None and not file_source and not getattr(adapter, "writes", False)
        else "",
        "kept_data": conn is None
        and (
            adapter.source in known["kept"]
            if known
            else (
                RawRecord.objects.filter(source=adapter.source).exists()
                or RawFile.objects.filter(source=adapter.source).exists()
            )
        ),
    }
    # the overview: one status, the last activity, how many data types are on
    off = set(conn.switched_off or []) if conn else set()
    row["active_types"] = len([n for n in adapter.data_types if n not in off])
    row["all_types"] = len(adapter.data_types)
    successes = [i["state"].last_success_at for i in states if i["state"].last_success_at]
    uploads = [d.last_upload_at for d in devices if d.last_upload_at]
    row["last_activity"] = max(successes or uploads) if (successes or uploads) else None
    from .pause import paused as paused_sources

    stopped = (known["paused"] if known and "paused" in known else paused_sources()).get(adapter.source)
    row["paused"] = stopped is not None and conn is not None and not file_source
    if conn is None:
        row["status"], row["status_text"] = "available", _("Not connected")
    elif row["paused"]:
        # ADR-0151: the administration paused this source for everybody
        row["status"], row["status_text"] = "paused", _("Paused for now")
    elif conn.status == SourceConnection.Status.PENDING:
        row["status"], row["status_text"] = "pending", _("Being checked")
    elif conn.status == SourceConnection.Status.NEEDS_ATTENTION:
        row["status"], row["status_text"] = "attention", _("Needs your attention")
    elif row["problems"]:
        partly = not any(p["all"] for p in row["problems"])
        row["status"] = "failing"
        row["status_text"] = _("Fetching partly disturbed") if partly else _("Fetching disturbed")
    else:
        row["status"], row["status_text"] = "ok", _("Connected")
    if not full:
        return row

    labels = {name: dt.label for name, dt in adapter.data_types.items()}
    runs = list(ImportRun.objects.filter(connection=conn).order_by("-started_at")[:8]) if conn else []
    for run in runs:
        run.data_type_label = labels.get(run.data_type, run.data_type)
    _mark_solved(conn, runs)
    stored = dict(
        RawRecord.objects.filter(source=adapter.source, deleted_at__isnull=True)
        .values_list("data_type")
        .annotate(n=Count("id"))
        .values_list("data_type", "n")
    )
    counts = []
    if file_source:
        counts = [{"label": dt.label, "count": stored.get(name, 0)} for name, dt in adapter.data_types.items()]
        counts.append({"label": _("Original files"), "count": RawFile.objects.filter(source=adapter.source).count()})
    choices = []
    if conn is not None:  # the data types the person may switch off (ADR-0030)
        choices = [
            {
                "name": name,
                "label": dt.label,
                "description": dt.description,
                "on": name not in off,
                "mapped": modules.mapped(adapter.source, name),
                "stored": stored.get(name, 0),
                "requires": [adapter.data_types[r].label for r in dt.requires if r in adapter.data_types],
            }
            for name, dt in adapter.data_types.items()
        ]
    row.update(
        {
            "runs": runs,
            "counts": counts,
            "choices": choices,
            "uploads": list(FileUpload.objects.filter(connection=conn).order_by("-created_at")[:5])
            if conn and file_source
            else [],
        }
    )
    return row


def overview_data(request) -> dict:
    """The source modules at a glance (ADR-0031), for the API: which are connected, their status, which others
    are available. Everything else on each module's page."""
    from django.utils import formats

    from core.rls import distinct_of

    connections = {c.source: c for c in SourceConnection.objects.all()}
    credentials = dict(SourceCredential.objects.values_list("connection_id", "created_at"))
    subject_id = request.user.subject_id
    from .pause import paused

    known = {
        "states": {},
        "devices": {},
        "paused": paused(),
        "kept": set(distinct_of("raw_record", "source", subject_id))
        | set(distinct_of("raw_file", "source", subject_id)),
    }
    for state in SyncState.objects.order_by("data_type"):
        known["states"].setdefault(state.connection_id, []).append(state)
    for device in SourceDevice.objects.order_by("created_at"):
        known["devices"].setdefault(device.connection_id, []).append(device)
    rows = []
    for adapter in registry.all_adapters():
        if getattr(adapter, "offered_by", "") and adapter.source not in connections:
            continue  # chosen on the other source's page (Outlook: Microsoft account or iCal address)
        if adapter.listed:
            conn = connections.get(adapter.source)
            rows.append(_row(adapter, conn, credentials.get(conn.pk) if conn else None, full=False, known=known))

    def card(row) -> dict:
        adapter = row["adapter"]
        if row["connection"] is None:
            meta = str(_how_connected(adapter, row["is_file_source"]))
            if row["kept_data"]:
                meta += " · " + _("data from an earlier connection is stored")
            lines = [meta]
        elif getattr(adapter, "writes", False):
            lines = [str(_("Writes your entries from here into a calendar of their own"))]
        else:
            last = row["last_activity"]
            first = (
                f"{_('Last upload') if row['is_file_source'] else _('Last fetch')}: "
                f"{formats.date_format(timezone.localtime(last), 'SHORT_DATETIME_FORMAT')}"
                if last
                else str(_("Nothing fetched yet"))
            )
            lines = [
                first,
                _("%(n)s of %(m)s data types on") % {"n": row["active_types"], "m": row["all_types"]},
            ]
        conn = row["connection"]
        switch = None
        if row["is_file_source"]:  # on or off for "+ Enter" right here (request, 2026-12-13
            switch = "on" if conn is not None and not (conn.options or {}).get(ENTRY_OFF) else "off"
            if conn is not None and switch == "off":
                lines = [str(_("Switched off: not under “+ Enter”; your data stays")), *lines[:1]]
        return {
            **_head(row),
            "href": reverse("sources:detail", args=[adapter.source]),
            "lines": lines,
            "switch": switch,
        }

    return {
        "connected": [card(r) for r in rows if r["connection"] is not None],
        "available": [card(r) for r in rows if r["connection"] is None],
        "order": reverse("health:source_order"),
    }


ENTRY_OFF = "entry_off"  # options: a file source switched off; its connection and data stay


def switch_file_source(request, source: str, on: bool) -> bool:
    """A source of files on or off (request, 2026-12-13: "einen Aktivieren/Deaktivieren-Button … so kann man sich
    einschalten, was man möchte"): on, it has its tile under "+ Enter"; off, the tile goes, the data stays. False
    when it is no such source."""
    try:
        adapter = registry.get(source)
    except registry.UnknownSource:
        return False
    if not isinstance(adapter, FileSource):
        return False
    conn = connection_or_none(source)
    if on and conn is None:
        subject_id = request.user.subject_id
        ensure_subject(subject_id)
        SourceConnection.objects.create(
            subject_id=subject_id, source=source, status=SourceConnection.Status.ACTIVE, initial_depth_days=0
        )
    elif conn is not None:
        options = {k: v for k, v in (conn.options or {}).items() if k != ENTRY_OFF}
        conn.options = options if on else {**options, ENTRY_OFF: True}
        conn.save(update_fields=["options", "updated_at"])
    messages.success(
        request,
        (_("%(name)s is on: you find it under “+ Enter”.") if on else _("%(name)s is off; your data stays."))
        % {"name": adapter.label},
    )
    return True


def _head(row) -> dict:
    """Name, logo and status of a source: on the overview and at the head of its page."""
    adapter = row["adapter"]
    return {
        "source": adapter.source,
        "name": str(adapter.label),
        "summary": str(adapter.summary),
        "logo": row["logo"] or "",
        "icon": row["icon"] or "plug",
        "status": row["status"],
        "status_text": str(row["status_text"]),
    }


def source_page(request, source) -> dict:
    """One source module for the API: status, problems, key or uploads, data types, the latest fetches and the
    latest values from it. What kindly says about the source comes in the words of sources/_detail.html (ADR-0162,
    addendum 2026-12-12: findings in the server's words); buttons and choices are data."""
    from django.template.loader import render_to_string

    adapter = adapter_or_404(source)
    conn = connection_or_none(source)
    credential = (
        SourceCredential.objects.filter(connection=conn).values_list("created_at", flat=True).first() if conn else None
    )
    row = _row(adapter, conn, credential)
    tasks = None
    if conn is not None and getattr(adapter, "target_type", ""):
        from . import todo

        chosen = todo.target(conn)
        tasks = {
            "choices": todo.choices(conn.subject_id, source),
            "chosen": chosen[0] if chosen else "",
            "word": adapter.target_word,
            "created": [t for t in todo.created(conn.subject_id) if t["service"] == str(adapter.label)][:10],
        }
    written = None
    if conn is not None and getattr(adapter, "writes", False):
        from .calendar_write import summary

        written = summary(conn)
    latest = contributions.latest_values(source) if conn else []
    context = {"row": row, "adapter": adapter, "conn": conn, "tasks": tasks, "written": written, "latest": latest}

    def part(name, wanted=True) -> str:
        if not wanted:
            return ""
        return render_to_string("sources/_detail.html", {**context, "part": name}, request=request).strip()

    file_source, writes, oauth = row["is_file_source"], getattr(adapter, "writes", False), adapter.oauth
    url = lambda name, *more: reverse(f"sources:{name}", args=[source, *more])  # noqa: E731
    actions = []
    if conn is None:
        actions.append(
            {"kind": "link", "label": str(_("Upload files")), "href": url("upload"), "main": True}
            if file_source
            else {"kind": "link", "label": str(_("Connect")), "href": url("connect"), "main": True}
        )
    elif file_source:
        actions += [
            {"kind": "link", "label": str(_("Upload files")), "href": url("upload"), "main": True},
            {"kind": "link", "label": str(_("Remove source")), "href": url("disconnect"), "main": False},
        ]
    else:
        again = (
            _("Check again")
            if conn.status == SourceConnection.Status.NEEDS_ATTENTION
            else _("Compare now")
            if writes
            else _("Fetch now")
        )
        only_place = set(getattr(adapter, "credential_fields", {}) or {}) == {"place"}
        actions.append({"kind": "sync", "label": str(again), "href": "", "main": True})
        if places.asked(adapter) and not oauth:  # the place on its own (request, 2026-12-21
            actions.append({"kind": "link", "label": str(_("Change place")), "href": url("place"), "main": False})
        if not only_place:
            actions.append(
                {
                    "kind": "link",
                    "label": str(_("Connect again") if oauth else _("Change key")),
                    "href": url("connect"),
                    "main": False,
                }
            )
        actions.append({"kind": "link", "label": str(_("Disconnect")), "href": url("disconnect"), "main": False})
    choices = [
        {
            "name": c["name"],
            "label": str(c["label"]),
            "description": str(c["description"]),
            "on": c["on"],
            "mapped": bool(c["mapped"]),
            "needs": _("Needs: %(types)s.") % {"types": ", ".join(str(r) for r in c["requires"])}
            if c["requires"]
            else "",
            "stored": ngettext("%(n)s record stored", "%(n)s records stored", c["stored"]) % {"n": c["stored"]}
            if c["stored"]
            else "",
            "delete": url("delete_type_data", c["name"]) if c["stored"] and not c["on"] else "",
        }
        for c in (row.get("choices") or [])
        if not writes
    ]
    return {
        **_head(row),
        "connected": conn is not None,
        "file_source": file_source,
        "writes": bool(writes),
        "problems": part("problems", bool(row["problems"])),
        "intro": part("intro", conn is None),
        "kept_data": url("delete_data") if conn is None and row["kept_data"] else "",
        "connection": part("connection", conn is not None),
        "actions": actions,
        "written": part("written", bool(written)),
        "tasks": {
            "intro": part("tasks"),
            "word": str(tasks["word"]),
            "choices": [{"id": str(key), "name": str(name)} for key, name in tasks["choices"]],
            "chosen": str(tasks["chosen"]),
            "created": part("created", bool(tasks["created"])),
        }
        if tasks
        else None,
        "write_settings": write_settings.form(conn, adapter) if conn is not None else [],
        "latest": part("latest", bool(latest)),
        "devices": part("devices", conn is not None and file_source),
        "device_add": url("device_add") if conn is not None and file_source else "",
        "counts": part("counts", conn is not None and file_source),
        "states": part("states", conn is not None and not file_source and bool(row["states"])),
        "choices": choices,
        "runs": part("runs", bool(row.get("runs"))),
    }


# The data sources are pages of the app (ADR-0162; frontend/src/features/sources); their data: sources/api.py.
# Uploading files stays a page of the server: it encrypts the file while it arrives (sources/uploads.py).
_PAGE = spa.shell("sources", _("Data sources"))
index = _PAGE


@login_required
def detail(request, source):
    adapter_or_404(source)
    return _PAGE(request)


detail.spa_frame = "sources"  # type: ignore[attr-defined]  # an address of the app (core.spa.routes)


def set_task_target(request, source, target) -> bool:
    """Where kindly's tasks go in a task service (ADR-0091); what there is to say goes to the messages."""
    from . import todo

    adapter = adapter_or_404(source)
    conn = connection_or_none(source)
    if conn is None or not getattr(adapter, "target_type", ""):
        raise Http404
    if todo.set_target(conn, target or ""):
        messages.success(request, _("Saved."))
        return True
    messages.error(request, _("Please choose one of the listed entries."))
    return False


def set_write_settings(request, source, values: dict) -> bool:
    """How kindly writes into the service (ADR-0170); what there is to say goes to the messages."""
    adapter = adapter_or_404(source)
    conn = connection_or_none(source)
    if conn is None or not write_settings.fields(adapter):
        raise Http404
    wrong = write_settings.store(conn, values, adapter)
    if wrong:
        messages.error(request, _("Not possible: %(fields)s.") % {"fields": ", ".join(wrong)})
        return False
    messages.success(request, _("Saved."))
    return True


@login_required
@require_POST
def task_target(request, source):
    set_task_target(request, source, request.POST.get("target", ""))
    return redirect("sources:detail", source=source)


def _interval_text(interval) -> str:
    minutes = round(interval.total_seconds() / 60)
    if minutes % 60:
        return ngettext("every %(n)s minute", "every %(n)s minutes", minutes) % {"n": minutes}
    hours = minutes // 60
    return ngettext("every hour", "every %(n)s hours", hours) % {"n": hours}


class ConnectForm(forms.Form):
    initial_depth_days = forms.TypedChoiceField(
        label=_("Initial import reaches back"),
        choices=DEPTH_CHOICES,
        coerce=int,
        initial=365,
    )

    def __init__(self, *args, adapter: Adapter, **kwargs):
        super().__init__(*args, **kwargs)
        plain = getattr(adapter, "credential_plain", ())
        for name, label in adapter.credential_fields.items():
            # Secrets are never rendered back into the page, not even after an error.
            widget = (
                forms.TextInput(attrs={"autocomplete": "off", "autocapitalize": "none", "spellcheck": "false"})
                if name in plain
                else forms.PasswordInput(render_value=False, attrs={"autocomplete": "off"})
            )
            self.fields[f"credential_{name}"] = forms.CharField(label=label, max_length=4000, strip=True, widget=widget)
        order = [f"credential_{n}" for n in adapter.credential_fields] + ["initial_depth_days"]
        if getattr(adapter, "risk_notice", False):
            # ADR-0038: a module that signs in like a browser, against the source's terms
            self.fields["risk"] = forms.BooleanField(
                label=_(
                    "I have read the notes above. I connect this source at my own risk and know that the source "
                    "may block my account."
                )
            )
            order.append("risk")
        self.order_fields(order)
        self.adapter = adapter

    def credentials(self) -> dict:
        return {name: self.cleaned_data[f"credential_{name}"] for name in self.adapter.credential_fields}


class OAuthConnectForm(forms.Form):
    initial_depth_days = forms.TypedChoiceField(
        label=_("Initial import reaches back"),
        choices=DEPTH_CHOICES,
        coerce=int,
        initial=365,
    )


OAUTH_SESSION = "kindly_oauth"


def _store_credential(request, source: str, conn: SourceConnection | None, depth: int, credentials: dict) -> None:
    """Create the connection (or reset it to "being verified") and store the
    credential encrypted for the worker."""
    subject_id = request.user.subject_id
    ensure_subject(subject_id)
    with transaction.atomic(using=DATABASE):
        if conn is None:
            conn = SourceConnection.objects.create(subject_id=subject_id, source=source, initial_depth_days=depth)
        else:
            # New key for an existing connection: verified again by the
            # worker, which also checks that it is still the same account.
            SourceCredential.objects.filter(connection=conn).delete()
            conn.status, conn.status_detail = SourceConnection.Status.PENDING, ""
            conn.save(update_fields=["status", "status_detail", "updated_at"])
        if "place" in credentials:
            places.forget(conn)  # the place given with the key counts
        key_id, ciphertext = crypto.encrypt(credentials, subject_id=subject_id, connection_id=conn.pk)
        SourceCredential.objects.create(subject_id=subject_id, connection=conn, key_id=key_id, ciphertext=ciphertext)


def _redirect_uri(request, source: str) -> str:
    return request.build_absolute_uri(reverse("sources:oauth_return", args=[source]))


def _asked(request, template, context, form, title, submit) -> dict:
    """A page that asks before something is connected, removed or deleted: the server's explanation
    (sources/_ask_*.html), the form as it stands (core/formdesc.py) and the word on its button."""
    from django.template.loader import render_to_string

    from core import formdesc

    return {
        "title": str(title),
        "intro": render_to_string(f"sources/_ask_{template}.html", context, request=request).strip(),
        "form": formdesc.describe(form),
        "submit": str(submit),
    }


def _name(adapter) -> str:
    return str(getattr(adapter, "short_label", "") or adapter.label)


def _how_connected(adapter, file_source: bool):
    """The way in, on the tile of a source not connected yet: a key only where a key is asked for."""
    fields = set(getattr(adapter, "credential_fields", {}) or {})
    if file_source:
        return _("By file upload")
    if getattr(adapter, "oauth", False):
        return _("With your login at the provider")
    if adapter.source == "demo" or not fields - {"place"}:
        return _("Without an account")  # synthetic data; the weather needs only a place
    if "url" in fields:
        if _other_way(adapter):
            return _("With your Microsoft account or the calendar's secret address")
        return _("With the calendar's secret address")
    if "password" in fields:
        return _("With your login at the provider")
    return _("With a personal key")


def _other_way(adapter) -> dict | None:
    """Outlook (request, 2026-12-12: one entry, two ways. The iCal page offers the Microsoft account, if kindly has
    an app at Microsoft (``KINDLY_MICROSOFT_CLIENT_ID``) and it is not connected yet."""
    other = getattr(adapter, "other_way", "")
    if not other or connection_or_none(other) is not None:
        return None
    try:
        found = registry.get(other)
    except registry.UnknownSource:
        return None
    return {"href": reverse("sources:connect", args=[other]), "label": found.label}


def ask_connect(request, source, post=None, item=None):
    """Connect a source, or give it a new key. (the page, None) while there is something to fill in;
    (None, where to go) when done: the source's own page, or the source's consent page (OAuth, ADR-0097)."""
    adapter = adapter_or_404(source)
    if isinstance(adapter, FileSource):
        # a source of files is switched on by hand, before the first file (request, 2026-12-12: only then does its
        # tile stand under "+ Enter"; disconnecting switches it off again
        if post is not None and connection_or_none(source) is None:  # only by a button: a link may be prefetched
            subject_id = request.user.subject_id
            ensure_subject(subject_id)
            SourceConnection.objects.create(
                subject_id=subject_id, source=source, status=SourceConnection.Status.ACTIVE, initial_depth_days=0
            )
        return None, reverse("sources:upload", args=[source])
    conn = connection_or_none(source)
    context = {"adapter": adapter, "connection": conn, "other_way": _other_way(adapter)}
    title = _("Connect %(name)s") % {"name": adapter.label}
    if adapter.oauth:
        # ADR-0097: the person agrees on the source's page; kindly never sees a password.
        # writing into a calendar (ADR-0140) fetches nothing: no depth to choose
        form = forms.Form(post) if getattr(adapter, "writes", False) else OAuthConnectForm(post)
        if post is not None and form.is_valid():
            state = secrets.token_urlsafe(32)
            request.session[OAUTH_SESSION] = {
                "source": source,
                "state": state,
                "depth": form.cleaned_data.get("initial_depth_days", 0),
            }
            return None, adapter.authorize_url(_redirect_uri(request, source), state)
        submit = _("Continue to %(name)s") % {"name": _name(adapter)}
        return _asked(request, "connect", context, form, title, submit), None
    form = ConnectForm(post, adapter=adapter)
    if post is not None and form.is_valid():
        _store_credential(request, source, conn, form.cleaned_data["initial_depth_days"], form.credentials())
        messages.success(
            request,
            _("The sign-in has been stored. It is being checked now.")
            if getattr(adapter, "risk_notice", False)
            else _("The key has been stored. It is being checked now."),
        )
        return None, reverse("sources:detail", args=[source])
    return _asked(request, "connect", context, form, title, _("Save and check")), None


@login_required
def oauth_return(request, source):
    """The source sends the person back here (ADR-0097) with a one-time code,
    or with an error when they declined. The code is stored encrypted; only
    the worker can exchange it for a token (the web process has no internet)."""
    adapter = adapter_or_404(source)
    if not adapter.oauth:
        raise Http404
    started = request.session.pop(OAUTH_SESSION, None)
    state = request.GET.get("state", "")
    if (
        not isinstance(started, dict)
        or started.get("source") != source
        or not state
        or not secrets.compare_digest(str(started.get("state", "")), state)
    ):
        messages.error(request, _("The connection could not be confirmed. Please start again."))
        return redirect("sources:detail", source)
    code = request.GET.get("code", "")
    if request.GET.get("error") or not code or len(code) > 2000:
        messages.info(request, _("You did not allow access. Nothing has been connected."))
        return redirect("sources:detail", source)
    depth = int(started.get("depth") if started.get("depth") is not None else 365)
    _store_credential(
        request,
        source,
        connection_or_none(source),
        depth,
        {"code": code, "redirect_uri": _redirect_uri(request, source)},
    )
    messages.success(request, _("Access has been granted. %(brand)s is completing the connection now."))
    return redirect("sources:detail", source)


class DisconnectForm(forms.Form):
    # Deliberately without a default: the user decides (requirements 2).
    data = forms.ChoiceField(
        label=_("What should happen to the imported data?"),
        choices=[("keep", _("Keep the imported data")), ("delete", _("Delete the imported data"))],
        widget=forms.RadioSelect,
    )


def ask_disconnect(request, source, post=None, item=None):
    adapter = adapter_or_404(source)
    conn = connection_or_none(source)
    if conn is None:
        return None, reverse("sources:index")
    form = DisconnectForm(post)
    if post is not None and form.is_valid():
        with transaction.atomic(using=DATABASE):
            # Credential, sync state and import runs go with the connection.
            conn.delete()
            if form.cleaned_data["data"] == "delete":
                delete_source_data(source)
        messages.success(request, _("The source has been disconnected."))
        return None, reverse("sources:index")
    title = _("Disconnect %(name)s") % {"name": adapter.label}
    return _asked(request, "disconnect", {"adapter": adapter}, form, title, _("Disconnect")), None


def delete_source_data(source: str, account: str | None = None) -> None:
    """Records and original files of one source, or of one account/device of
    it (the user's rows only, RLS)."""
    scope = {"source": source} if account is None else {"source": source, "external_account_id": account}
    RawRecord.objects.filter(**scope).delete()
    # Deleting the blobs deletes the file entries and their chunks with them.
    Blob.objects.filter(pk__in=RawFile.objects.filter(**scope).values("blob_id")).delete()


class DeleteDataForm(forms.Form):
    confirm = forms.BooleanField(label=_("Yes, delete the kept data of this source"))


def ask_delete_data(request, source, post=None, item=None):
    adapter = adapter_or_404(source)
    if connection_or_none(source) is not None:
        return None, reverse("sources:index")  # disconnect first
    form = DeleteDataForm(post)
    if post is not None and form.is_valid():
        with transaction.atomic(using=DATABASE):
            delete_source_data(source)
        messages.success(request, _("The data has been deleted."))
        return None, reverse("sources:index")
    title = _("Delete the data of %(name)s") % {"name": adapter.label}
    return _asked(request, "delete_data", {"adapter": adapter}, form, title, _("Delete")), None


def _mark_solved(conn, runs) -> None:
    """A failed run stays in the history, but once a later run of the same
    data type succeeded (for a failed sign-in check: any later success), it
    is marked solved with the time, so an old error does not look current."""
    failed = [r for r in runs if r.status == ImportRun.Status.FAILED]
    if not failed:
        return
    later = list(
        ImportRun.objects.filter(
            connection=conn, status=ImportRun.Status.SUCCESS, started_at__gt=min(r.started_at for r in failed)
        )
        .order_by("started_at")
        .values_list("data_type", "started_at")
    )
    for run in failed:
        run.solved_at = next(
            (
                at
                for data_type, at in later
                if at > run.started_at and (data_type == run.data_type or not run.data_type)
            ),
            None,
        )


def choose_data_types(request, source, wanted) -> bool:
    """Which data types kindly fetches (ADR-0030). Switching off stops fetching; what is stored stays. A data type
    another one needs is kept on as long as that one is on. False without a connection."""
    adapter = adapter_or_404(source)
    conn = connection_or_none(source)
    if conn is None:
        return False
    on = {name for name in wanted if name in adapter.data_types}
    for name in list(on):
        on.update(adapter.data_types[name].requires)
    off = sorted(set(adapter.data_types) - on)
    switched_on = set(conn.switched_off or []) - set(off)
    with transaction.atomic(using=DATABASE):
        conn.switched_off = off
        conn.save(update_fields=["switched_off", "updated_at"])
        if switched_on:  # continue where it stopped, right away
            SyncState.objects.filter(connection=conn, data_type__in=switched_on).update(next_run_at=timezone.now())
    messages.success(request, _("Saved. %(brand)s fetches only the data types you chose."))
    return True


@login_required
@require_POST
def data_types(request, source):
    if not choose_data_types(request, source, request.POST.getlist("on")):
        return redirect("sources:index")
    return redirect("sources:detail", source)


class DeleteTypeForm(forms.Form):
    confirm = forms.BooleanField(label=_("Yes, delete the stored data of this data type"))


def ask_delete_type(request, source, post=None, item=None):
    """The stored data of one switched-off data type (ADR-0030): its raw records, what kindly made of them and
    its original files."""
    adapter = adapter_or_404(source)
    conn = connection_or_none(source)
    data_type = item
    if data_type not in adapter.data_types:
        raise Http404
    if conn is not None and data_type not in (conn.switched_off or []):
        return None, reverse("sources:index")  # switch it off first, or it comes back with the next fetch
    form = DeleteTypeForm(post)
    if post is not None and form.is_valid():
        with transaction.atomic(using=DATABASE):
            RawRecord.objects.filter(source=source, data_type=data_type).delete()
            if isinstance(adapter, FileSource):
                files = [
                    f.pk
                    for f in RawFile.objects.filter(source=source).only("pk", "path", "blob_id")
                    if adapter.data_type_of_file(f.path) == data_type
                ]
                Blob.objects.filter(pk__in=RawFile.objects.filter(pk__in=files).values("blob_id")).delete()
            # switched on again later, it starts from the beginning
            SyncState.objects.filter(connection=conn, data_type=data_type).update(
                cursor=None,
                complete_until=None,
                backfill_until=None,
                last_success_at=None,
                failures=0,
                last_error="",
                last_error_kind="",
                last_error_detail="",
            )
        signals.changed(request.user.subject_id, by_person=True)
        messages.success(request, _("The data has been deleted."))
        return None, reverse("sources:detail", args=[source])
    kind = adapter.data_types[data_type]
    title = _("Delete “%(type)s” of %(name)s") % {"type": kind.label, "name": adapter.label}
    context = {"adapter": adapter, "data_type": kind}
    return _asked(request, "delete_type_data", context, form, title, _("Delete")), None


def start_sync(request, source) -> None:
    """Fetch now, check the key again, or compare the calendar again; what there is to say goes to the messages."""
    conn = connection_or_none(source)
    if conn is not None:
        if conn.status == SourceConnection.Status.NEEDS_ATTENTION:
            # Check the stored key again (e.g. after a problem at the source).
            conn.status, conn.status_detail = SourceConnection.Status.PENDING, ""
            conn.save(update_fields=["status", "status_detail", "updated_at"])
        elif getattr(adapter_or_404(source), "writes", False):  # ADR-0140: compare and write again
            from .calendar_write import mark

            mark(conn.subject_id)
            messages.info(request, _("Your entries are being compared now."))
            return
        else:
            # not while a run holds the lease, and not against the source's own rate limit (IMP-07)
            running = ImportRun.objects.filter(connection=conn, status=ImportRun.Status.RUNNING).values_list(
                "data_type", flat=True
            )
            (
                SyncState.objects.filter(connection=conn)
                .exclude(data_type__in=list(running))
                .exclude(last_error_kind="rate", next_run_at__gt=timezone.now())
                .update(next_run_at=timezone.now())
            )
        messages.info(request, _("The import will start shortly."))


@login_required
@require_POST
def sync_now(request, source):
    start_sync(request, source)
    return redirect("sources:detail", source)


# --- Uploads (ADR-0011) -------------------------------------------------------------


def time_zone_choices():
    import zoneinfo

    return [(z, z) for z in sorted(zoneinfo.available_timezones()) if "/" in z and not z.startswith("Etc/")]


class UploadForm(forms.Form):
    device_tz = forms.ChoiceField(
        label=_("Time zone the device clock is set to"),
        initial="Europe/Berlin",
        help_text=_(
            "The card only contains local times. If you travelled with the device, choose the zone it was set to."
        ),
    )
    device_hint = forms.ChoiceField(
        label=_("Device"),
        required=False,
        help_text=_("Only needed for files that do not name their device, e.g. the settings alone."),
    )

    def __init__(self, *args, devices=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["device_tz"].choices = time_zone_choices()
        registered = [d for d in devices if d.external_id]
        if len(registered) > 1:
            self.fields["device_hint"].choices = [("", _("recognise from the files"))] + [
                (d.external_id, f"{d.external_id} {d.label}".strip()) for d in registered
            ]
        else:
            del self.fields["device_hint"]


@csrf_exempt  # checked below, after the upload handler is in place
def upload(request, source):
    """
    Upload an archive for a file source. The handler must be installed before
    anything reads the request body, so the CSRF check runs afterwards
    (Django's documented pattern for custom upload handlers).

    Login and reauthentication are checked here instead of with decorators:
    allauth stashes the POST data of a request it turns away, which would
    read the upload with Django's default handlers (temporary file in plain
    text). Until both checks pass, file bytes are discarded.
    """
    if request.method == "POST":
        request.upload_handlers = [DiscardingUploadHandler(request)]
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())
    reauth.raise_if_reauthentication_required(request)
    adapter = adapter_or_404(source)
    if not isinstance(adapter, FileSource):
        raise Http404
    handler = None
    if request.method == "POST":
        try:
            length = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            length = 0
        if length > adapter.max_upload_bytes + 1024 * 1024:
            messages.error(request, _("The file is too large."))
            return redirect("sources:upload", source)
        from .files import QUOTA_BYTES, used_bytes

        if used_bytes(request.user.subject_id) + length > QUOTA_BYTES:  # U-2: no account fills the disk
            messages.error(request, _("Your space for original files is full (20 GB). Please ask the administration."))
            return redirect("sources:upload", source)
        subject_id = request.user.subject_id
        ensure_subject(subject_id)
        conn = connection_or_none(source)
        if conn is None:
            conn = SourceConnection.objects.create(
                subject_id=subject_id,
                source=source,
                status=SourceConnection.Status.ACTIVE,
                initial_depth_days=0,
            )
        handler = EncryptingUploadHandler(request, connection=conn, max_bytes=adapter.max_upload_bytes)
        request.upload_handlers = [handler]
    return _upload(request, adapter, handler)


@csrf_protect
def _upload(request, adapter, handler):
    conn = connection_or_none(adapter.source)
    devices = list(SourceDevice.objects.filter(connection=conn)) if conn else []
    form = UploadForm(
        request.POST or None, devices=devices, initial={"device_tz": timezone.get_current_timezone_name()}
    )
    if request.method == "POST":
        received = request.FILES.get(FIELD)
        if isinstance(received, ReceivedUpload) and form.is_valid() and not handler.too_large:
            upload = received.upload
            upload.device_tz, upload.status = form.cleaned_data["device_tz"], FileUpload.Status.UPLOADED
            upload.device_hint = form.cleaned_data.get("device_hint") or ""
            upload.save(update_fields=["device_tz", "device_hint", "status"])
            messages.success(request, _("The file has been received. It is being imported now."))
            return redirect("sources:detail", adapter.source)
        if handler is not None and handler.upload is not None:
            # Incomplete, too large or invalid: nothing of it is kept.
            upload = handler.upload
            Blob.objects.filter(pk=upload.blob_id).delete()
            upload.delete()
        if handler is not None and handler.too_large:
            messages.error(request, _("The file is too large."))
        elif received is None:
            form.add_error(None, _("Please choose a file."))
    from django.utils.translation import gettext

    return render(
        request,
        "sources/upload.html",
        {
            "adapter": adapter,
            "switched_on": connection_or_none(adapter.source) is not None,
            "form": form,
            "field": FIELD,
            "max_gb": adapter.max_upload_bytes // 1024**3,
            # ADR-0160: the words of the script that sends in pieces
            "upload_words": {
                "preparing": gettext("Preparing the folder: %(done)s of %(total)s MB read …"),
                "sending": gettext(
                    "%(done)s of %(total)s MB sent, about %(minutes)s min left. You may keep using the "
                    "device; leave this page open."
                ),
                "retry": gettext("The connection broke off; trying again …"),
                "offline": gettext("No internet connection; it goes on by itself as soon as there is one again …"),
                "finishing": gettext("All parts have arrived; handing the file over for the import …"),
                "resume": gettext("Choose the same file again and press “Upload”: it goes on where it stopped."),
                "signin": gettext("Please sign in again."),
                "gone": gettext("The upload was removed; please start again."),
                "failed": gettext("The upload failed."),
                "cancelled": gettext("Cancelled."),
                "empty": gettext("The folder holds no files to upload."),
                "checking": gettext("Comparing with what %(brand)s has already: %(done)s of %(total)s files …"),
                "nothing_new": gettext("Everything on the card is with %(brand)s already; nothing to upload."),
                "skipped": gettext("%(n)s files are with %(brand)s already and unchanged; only the others go."),
                "too_large": gettext("The file is too large."),
            },
        },
    )


# --- Devices of a file source (ADR-0011) ---------------------------------------------

DEVICE_ID = r"^[A-Za-z0-9-]{1,64}$"


class AddDeviceForm(forms.Form):
    external_id = forms.RegexField(
        label=_("Serial number of the device"),
        regex=DEVICE_ID,
        required=False,
        max_length=64,
        help_text=_("Leave empty to take it from the next upload of a device that is not registered yet."),
    )


class PlaceForm(forms.Form):
    place = forms.CharField(max_length=places.LONGEST, strip=True)

    def __init__(self, *args, adapter, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["place"].label = adapter.credential_fields["place"]


def ask_place(request, source, post=None, item=None):
    """The place of a weather source, without the key (request, 2026-12-21: checked again at once."""
    adapter = adapter_or_404(source)
    if not places.asked(adapter) or getattr(adapter, "oauth", False):
        raise Http404
    conn = connection_or_none(source)
    if conn is None:
        return None, reverse("sources:connect", args=[source])
    known = places.current(conn)
    form = PlaceForm(post, adapter=adapter, initial={"place": known})
    if post is not None and form.is_valid():
        places.store(conn, form.cleaned_data["place"])
        messages.success(request, _("The place has been stored. It is being checked now."))
        return None, reverse("sources:detail", args=[source])
    title = _("Place for %(name)s") % {"name": adapter.label}
    context = {"adapter": adapter, "known": bool(known)}
    return _asked(request, "place", context, form, title, _("Save and check")), None


def ask_device_add(request, source, post=None, item=None):
    adapter = adapter_or_404(source)
    if not isinstance(adapter, FileSource):
        raise Http404
    conn = connection_or_none(source)
    form = AddDeviceForm(post)
    if post is not None and form.is_valid():
        external_id = form.cleaned_data["external_id"].strip()
        if conn is not None and SourceDevice.objects.filter(connection=conn, external_id=external_id).exists():
            form.add_error(
                "external_id",
                _("This device is already registered.")
                if external_id
                else _("A device to be taken from the next upload is already waiting."),
            )
        else:
            with transaction.atomic(using=DATABASE):
                if conn is None:
                    ensure_subject(request.user.subject_id)
                    conn = SourceConnection.objects.create(
                        subject_id=request.user.subject_id,
                        source=source,
                        status=SourceConnection.Status.ACTIVE,
                        initial_depth_days=0,
                    )
                SourceDevice.objects.create(subject_id=conn.subject_id, connection=conn, external_id=external_id)
            messages.success(request, _("The device has been added."))
            return None, reverse("sources:detail", args=[source])
    title = _("Add a %(name)s device") % {"name": adapter.label}
    return _asked(request, "device_add", {"adapter": adapter}, form, title, _("Add device")), None


class RemoveDeviceForm(forms.Form):
    # Deliberately without a default, like disconnecting (requirements 2).
    data = forms.ChoiceField(
        label=_("What should happen to the data of this device?"),
        choices=[("keep", _("Keep the data of this device")), ("delete", _("Delete the data of this device"))],
        widget=forms.RadioSelect,
    )


def ask_device_remove(request, source, post=None, item=None):
    adapter = adapter_or_404(source)
    conn = connection_or_none(source)
    device = (
        SourceDevice.objects.filter(pk=item, connection=conn).first() if conn and str(item or "").isdigit() else None
    )
    if not isinstance(adapter, FileSource) or device is None:
        raise Http404
    form = RemoveDeviceForm(post)
    if post is not None and form.is_valid():
        with transaction.atomic(using=DATABASE):
            if form.cleaned_data["data"] == "delete" and device.external_id:
                delete_source_data(source, account=device.external_id)
            device.delete()
        messages.success(request, _("The device has been removed. Uploads from it are refused from now on."))
        return None, reverse("sources:detail", args=[source])
    context = {"adapter": adapter, "device": device}
    return _asked(request, "device_remove", context, form, _("Remove device"), _("Remove device")), None


# Each of these asks before it acts and needs a fresh sign-in; for the pages below and the API (sources/api.py).
ASK = {
    "connect": ask_connect,
    "disconnect": ask_disconnect,
    "delete-data": ask_delete_data,
    "delete-type": ask_delete_type,
    "device-add": ask_device_add,
    "device-remove": ask_device_remove,
    "place": ask_place,
}


def _ask_view(what):
    """The page of one question: the app's; a form sent without the app is still taken and answered by a redirect."""

    @login_required
    @reauthentication_required
    def view(request, source, data_type=None, device_id=None):
        item = data_type if data_type is not None else device_id
        post = request.POST if request.method == "POST" else None
        page, target = ASK[what](request, source, post, item)
        if target:
            return redirect(target)
        if post is None:
            return _PAGE(request)
        for field in page["form"]["fields"]:  # what is wrong, as messages; the app shows it at the fields
            for error in field["errors"]:
                messages.error(request, f"{field['label']}: {error}")
        for error in page["form"]["errors"]:
            messages.error(request, error)
        return redirect(request.get_full_path())

    setattr(view, "spa_frame", "sources")  # noqa: B010 - an address of the app (core.spa.routes)
    return view


connect = _ask_view("connect")
disconnect = _ask_view("disconnect")
delete_data = _ask_view("delete-data")
delete_type_data = _ask_view("delete-type")
device_add = _ask_view("device-add")
device_remove = _ask_view("device-remove")
place = _ask_view("place")

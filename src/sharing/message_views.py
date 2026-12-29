"""Pages for messages (ADR-0149): the person's conversations with the professionals they share with, and the
professional's with the people who share with them."""

from __future__ import annotations

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from core import spa
from core.rls import ensure_subject

from . import messages as M
from .models import Message, Share
from .views import _people, describe

REFUSED = {
    "empty": gettext_lazy("Please write something first."),
    "closed": gettext_lazy("This conversation is closed: the sharing has ended."),
    "off": gettext_lazy("Messages are switched off for this sharing."),
    "too_many": gettext_lazy("Many messages within an hour; please wait a little."),
}


class MessageForm(forms.Form):
    text = forms.CharField(
        label=gettext_lazy("Message"), max_length=M.MAX, widget=forms.Textarea(attrs={"rows": 4, "maxlength": M.MAX})
    )


# --- The person -----------------------------------------------------------------------------------------------


def _not_urgent(request) -> str:
    """The line under every conversation: not for emergencies, and where help is day and night (the server's own
    words and numbers, as on the professionals' page)."""
    from django.template.loader import render_to_string

    return render_to_string("sharing/_not_urgent.html", request=request).strip()


def _state(open_now: bool, active: bool) -> str:
    return "open" if open_now else "off" if active else "ended"


def person_talks(request) -> dict:
    """The person's conversations with the professionals they share with; for the API."""
    from django.utils import formats
    from django.utils.text import Truncator

    ensure_subject(request.user.subject_id)
    shares = M.person_shares(request.user.subject_id)
    people = _people([s.grantee_id for s in shares])
    talks = M.conversations(shares, Message.PERSON)
    M.opened(request.user)
    rows = []
    for t in talks:
        who = describe(people.get(t["share"].grantee_id))
        last = t["last"]
        rows.append(
            {
                "id": t["share"].pk,
                "name": str(who.get("name") or _("Someone")),
                "initials": str(who.get("initials") or "?"),
                "unread": t["unread"],
                "last": f"{formats.date_format(timezone.localtime(last.created_at), 'SHORT_DATETIME_FORMAT')} · "
                f"{Truncator(t['last_text']).chars(90)}"
                if last
                else "",
                "state": _state(t["open"], t["active"]),
            }
        )
    return {"talks": rows, "help": _not_urgent(request)}


def _own_share(request, pk) -> Share:
    share = Share.objects.filter(pk=pk, subject_id=request.user.subject_id).first()
    if share is None or share not in M.person_shares(request.user.subject_id):
        raise Http404
    return share


def person_talk(request, pk) -> dict:
    """One conversation for the API; reading it marks the other side's messages as read."""
    from django.utils import formats

    share = _own_share(request, pk)
    M.mark_read(share, Message.PERSON)
    M.opened(request.user)
    who = describe(_people([share.grantee_id]).get(share.grantee_id))
    note = " · ".join(str(part) for part in (who.get("profession"), who.get("organisation")) if part)
    return {
        "id": share.pk,
        "name": str(who.get("name") or _("Someone")),
        "who_note": note,
        "items": [
            {
                "id": i["message"].pk,
                "mine": i["mine_side"] == Message.PERSON,
                "at": formats.date_format(timezone.localtime(i["at"]), "SHORT_DATETIME_FORMAT"),
                "text": i["text"],
                "read": bool(i["mine_side"] == Message.PERSON and i["message"].read_at),
            }
            for i in M.thread(share)
        ],
        "state": _state(M.possible(share) and not share.messages_off, M.possible(share)),
        "most": M.MAX,
        "help": _not_urgent(request),
    }


def person_send(request, pk, text) -> bool:
    """Write to the professional of this share; what stands in the way goes to the messages."""
    share = _own_share(request, pk)
    try:
        M.send(share, Message.PERSON, (text or "")[: M.MAX])
    except M.Refused as exc:
        messages.error(request, REFUSED[str(exc)])
        return False
    return True


def person_switch_messages(request, pk, off: bool) -> None:
    """The person closes or opens the conversation with this professional; what was written stays."""
    share = _own_share(request, pk)
    share.messages_off = off
    share.save(update_fields=["messages_off"])
    messages.success(
        request, _("Messages are off for this sharing.") if share.messages_off else _("Messages are possible again.")
    )


# The person's messages are pages of the app (ADR-0162; frontend/src/features/sharing): Messages.tsx
_PAGE = spa.shell("messages", _("Messages"))


@login_required
def person_list(request):
    if request.user.accompanies:
        return redirect("care:messages")
    return _PAGE(request)


person_list.spa_frame = "messages"  # type: ignore[attr-defined]  # an address of the app (core.spa.routes)


@login_required
def person_thread(request, pk):
    if request.user.accompanies:
        raise Http404
    _own_share(request, pk)
    if request.method != "POST":
        return _PAGE(request)
    form = MessageForm(request.POST)
    if form.is_valid() and person_send(request, pk, form.cleaned_data["text"]):
        return redirect(f"{request.path}#latest")
    return redirect(request.path)


person_thread.spa_frame = "messages"  # type: ignore[attr-defined]


@login_required
@require_POST
def person_switch(request, pk):
    person_switch_messages(request, pk, request.POST.get("messages") == "off")
    return redirect("sharing:message_thread", pk)


# --- The professional -----------------------------------------------------------------------------------------


def _professional(request):
    user = request.user
    if not user.accompanying_approved or not user.is_professional:  # caring relatives write no messages (ADR-0153)
        raise Http404


@login_required
def professional_list(request):
    _professional(request)
    now = timezone.now()
    shares = [
        s
        for s in Share.objects.filter(grantee_id=request.user.subject_id).order_by("-created_at")
        if M.possible(s, now)
    ]
    people = _people([s.subject_id for s in shares])
    talks = M.conversations(shares, Message.GRANTEE)
    for t in talks:
        t["who"] = describe(people.get(t["share"].subject_id))
    M.opened(request.user)
    return render(request, "sharing/messages.html", {"talks": talks, "side": "grantee"})


@login_required
def professional_thread(request, pk):
    _professional(request)
    share = Share.objects.filter(pk=pk, grantee_id=request.user.subject_id).first()
    if share is None or not M.possible(share):
        raise Http404
    form = MessageForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            M.send(share, Message.GRANTEE, form.cleaned_data["text"])
        except M.Refused as exc:
            messages.error(request, REFUSED[str(exc)])
        else:
            return redirect(f"{request.path}#latest")
    M.mark_read(share, Message.GRANTEE)
    M.opened(request.user)
    who = describe(_people([share.subject_id]).get(share.subject_id))
    return render(
        request,
        "sharing/thread.html",
        {
            "share": share,
            "who": who,
            "items": M.thread(share),
            "form": form,
            "side": "grantee",
            "open": not share.messages_off,
            "active": True,
            "back": "care:messages",
        },
    )


def context(request) -> dict:
    """The number of unread messages for the menu (ADR-0149)."""
    user = getattr(request, "user", None)
    if (
        user is None
        or not user.is_authenticated
        or user.is_staff
        or user.is_superuser
        or not user.subject_id
        or request.path.startswith("/static/")
    ):
        return {}
    try:
        if user.accompanies:
            count = (
                M.unread_for_professional(user.subject_id) if user.accompanying_approved and user.is_professional else 0
            )
        else:
            count = M.unread_for_person(user.subject_id)
    except Exception:  # noqa: BLE001 - the menu never fails over a count
        count = 0
    found = {"messages_unread": count}
    if not user.accompanies:  # the icon in the head (ADR-0167, E4)
        try:
            found["messages_shown"] = count > 0 or M.has_conversations(user.subject_id)
        except Exception:  # noqa: BLE001 - the head never fails over it
            found["messages_shown"] = False
    if user.accompanies and user.accompanying_approved:
        found["pro_nav"] = pro_nav(request, user, count)
    return found


def pro_nav(request, user, unread: int) -> list[dict]:
    """The menu of a professional or relative account (ADR-0157, E5): Overview · People · Messages, the current
    one marked (``aria-current``), also on the pages below it (a person view belongs to "People"). A relative account
    with one person: that person's name instead of the list."""
    from django.urls import reverse
    from django.utils.translation import gettext as _
    from django.utils.translation import pgettext

    path = request.path
    care, talks = reverse("care:index"), reverse("care:messages")
    current = (
        "messages"
        if path.startswith(talks)
        else "people"
        if path.startswith(care) and not path.startswith(reverse("care:packages"))
        else "overview"
        if path == reverse("home")
        else ""
    )
    people = {
        "key": "people",
        "url": care,
        "icon": "users",
        "label": pgettext("menu", "People"),
        "short": pgettext("menu", "People"),
    }
    if user.is_relative:
        from django.utils import timezone

        from .models import Share
        from .views import _people, describe

        now = timezone.now()
        shares = [s for s in Share.objects.filter(grantee_id=user.subject_id) if s.is_active(now)]
        people["label"] = people["short"] = _("People I care for")
        if len(shares) == 1:
            who = describe(_people([shares[0].subject_id]).get(shares[0].subject_id))
            people.update(
                url=reverse("care:person", args=[shares[0].pk]),
                label=who.get("name") or shares[0].label,
                short=who.get("name") or shares[0].label,
            )
    items = [
        {"key": "overview", "url": reverse("home"), "icon": "house", "label": _("Overview"), "short": _("Overview")},
        people,
    ]
    if user.is_professional:
        items.append(
            {
                "key": "messages",
                "url": talks,
                "icon": "message-square-text",
                "label": _("Messages"),
                "short": _("Messages"),
                "count": unread,
            }
        )
    for item in items:
        item["active"] = item["key"] == current
    return items

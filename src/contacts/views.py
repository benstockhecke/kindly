"""
The address book (ADR-0043): own contacts, and professionals with a kindly
account found by name in a live search. A linked contact shows the
professional's current business details; when they change, the person is
told and sees what changed.

The directory lists only approved professionals who did not leave it; it
answers from three letters on and at most a few names, so it cannot be used
to list everyone.
"""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.db.models import Q
from django.http import Http404, JsonResponse
from django.shortcuts import redirect
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_GET

from core import spa
from core.rls import ensure_subject

from .models import ROLES, Contact

SALT = "kindly.contacts.directory"
MIN_QUERY = 3
MAX_RESULTS = 8
# Searches per account: enough for typing names, too few to walk the directory.
LIMITS = ((60, 10 * 60), (300, 24 * 3600))  # (searches, seconds)
FIELDS = ("name", "organisation", "phone", "email", "address")
ROLE_OF_PROFESSION = {
    "doctor": "specialist",
    "psychotherapist": "psychotherapy",
    "physiotherapist": "therapy",
    "occupational": "therapy",
    "nutrition": "other",
    "trainer": "other",
    "care": "other",
    "addiction": "other",
    "midwife": "other",
    "diabetes": "other",
    "peer": "other",
    "other": "other",
}


def _professionals():
    User = get_user_model()
    return User.objects.filter(
        account_type="professional", review="approved", is_active=True, deletion_requested_at__isnull=True
    )


def directory(user, query: str) -> tuple[list[dict], bool]:
    """The directory: approved, listed professionals by name, practice or place, each with a token to link them.
    (results, limited): limited when the person searched too often. For the page's live search and the API."""
    query = (query or "").strip()
    if len(query) < MIN_QUERY:
        return [], False
    if _too_many(user.pk):
        return [], True
    found = (
        _professionals()
        .filter(listed=True)
        .filter(
            Q(first_name__icontains=query) | Q(organisation__icontains=query) | Q(practice_address__icontains=query)
        )
        .order_by("first_name")[:MAX_RESULTS]
    )
    return [{"token": signing.dumps(u.pk, salt=SALT), **u.directory_entry()} for u in found], False


@login_required
@require_GET
def search(request):
    results, limited = directory(request.user, request.GET.get("q") or "")
    if limited:
        return JsonResponse({"results": [], "limited": True}, status=429)
    return JsonResponse({"results": results})


def _too_many(user_id) -> bool:
    """Counts the account's searches in fixed windows (the cache); true once
    one of the limits is reached."""
    from time import time

    from django.core.cache import cache

    now, over = int(time()), False
    for count, seconds in LIMITS:
        key = f"contacts-search:{user_id}:{seconds}:{now // seconds}"
        if cache.add(key, 1, seconds):
            continue
        try:
            over = cache.incr(key) > count or over
        except ValueError:  # expired in between
            cache.set(key, 1, seconds)
    return over


def _current(subject_ids) -> dict:
    """pseudonym -> the professional's current business details (or None)."""
    return {u.subject_id: u.directory_entry() for u in _professionals().filter(subject_id__in=list(subject_ids))}


def _view(contact: Contact, current: dict) -> dict:
    """A contact as shown: a linked one with the professional's details and
    what changed since the person last looked."""
    shown = {f: getattr(contact, f) for f in FIELDS}
    entry = {"contact": contact, "linked": bool(contact.linked), "gone": False, "changes": [], "profession": ""}
    if contact.linked:
        now = current.get(contact.linked)
        if now is None:
            entry["gone"] = True  # account removed or no longer approved: what was last seen stays
            shown.update({f: contact.seen.get(f, shown[f]) for f in FIELDS})
        else:
            shown.update({f: now.get(f, "") for f in FIELDS})
            entry["profession"] = now.get("profession", "")
            entry["changes"] = [
                {"field": f, "before": contact.seen.get(f, ""), "after": now.get(f, "")}
                for f in FIELDS
                if contact.seen.get(f, "") != now.get(f, "")
            ]
    entry.update(shown)
    return entry


def address_book(subject_id) -> list[dict]:
    contacts = list(Contact.objects.filter(subject_id=subject_id))
    current = _current({c.linked for c in contacts if c.linked})
    return [_view(c, current) for c in contacts]


def changed(subject_id) -> list[dict]:
    """Linked contacts whose details changed since the person last looked
    (for the start page)."""
    return [e for e in address_book(subject_id) if e["changes"]]


def _resolve(token: str):
    try:
        pk = signing.loads(token, salt=SALT, max_age=3600)
    except signing.BadSignature:
        return None
    return _professionals().filter(pk=pk).first()


def act(request, post) -> bool:
    """What the address book can do, from ``post`` (the form's fields): "add" a contact (linked with a professional
    of the directory by its token, or the person's own), or "edit", "seen", "unlink", "delete" one of theirs by
    its id. False when that contact is not theirs or the action is unknown. What there is to say goes to the
    messages. For the page's forms and the API."""
    subject_id = request.user.subject_id
    action = post.get("action")
    if action == "add":
        role = post.get("role") if post.get("role") in dict(ROLES) else "other"
        token = post.get("professional", "")
        if token:
            professional = _resolve(token)
            if professional is None:
                messages.error(request, _("This entry of the directory is no longer available."))
                return True
            details = professional.directory_entry()
            if Contact.objects.filter(subject_id=subject_id, linked=professional.subject_id).exists():
                messages.info(request, _("%(name)s is already in your address book.") % {"name": details["name"]})
                return True
            Contact.objects.create(
                subject_id=subject_id,
                linked=professional.subject_id,
                seen=details,
                role=ROLE_OF_PROFESSION.get(professional.profession, role) if role == "other" else role,
                note=post.get("note", "")[:500],
                **{f: details.get(f, "")[:200] for f in FIELDS},
            )
            messages.success(
                request,
                _("%(name)s is in your address book, linked with their %(brand)s account.") % {"name": details["name"]},
            )
        else:
            name = post.get("name", "").strip()
            if not name:
                messages.error(request, _("Please enter a name."))
                return True
            Contact.objects.create(
                subject_id=subject_id,
                role=role,
                note=post.get("note", "")[:500],
                **{f: post.get(f, "").strip()[:200] for f in FIELDS if f != "name"},
                name=name[:120],
            )
            messages.success(request, _("Saved, only for you."))
    else:
        contact = Contact.objects.filter(pk=post.get("id") or None, subject_id=subject_id).first()
        if contact is None:
            return False
        if action == "delete":
            contact.delete()
            messages.success(request, _("The contact has been deleted."))
        elif action == "seen":
            current = _current([contact.linked]).get(contact.linked)
            if current:
                contact.seen = current
                contact.save(update_fields=["seen", "updated_at"])
        elif action == "unlink":
            current = _current([contact.linked]).get(contact.linked) or contact.seen
            for f in FIELDS:
                setattr(contact, f, (current.get(f) or getattr(contact, f))[:200])
            contact.linked, contact.seen = None, {}
            contact.save()
            messages.success(request, _("The link has been removed; the details stay as your own entry."))
        elif action == "edit":
            contact.role = post.get("role") if post.get("role") in dict(ROLES) else contact.role
            contact.note = post.get("note", "")[:500]
            contact.in_crisis_plan = post.get("in_crisis_plan") == "on"
            if not contact.linked:  # a linked contact's details come from the professional
                for f in FIELDS:
                    value = post.get(f, "").strip()
                    if f != "name" or value:
                        setattr(contact, f, value[:200])
            contact.save()
            messages.success(request, _("Saved."))
        else:
            return False
    return True


def listing(subject_id) -> dict:
    """The address book as shown: professionals and services, people the person trusts; for the API."""

    def shown(e) -> dict:
        contact = e["contact"]
        return {
            "id": contact.pk,
            "name": e["name"],
            "organisation": e["organisation"],
            "phone": e["phone"],
            "email": e["email"],
            "address": e["address"],
            "profession": str(e["profession"] or ""),
            "role": contact.role,
            "role_name": str(contact.get_role_display()),
            "note": contact.note,
            "in_crisis_plan": contact.in_crisis_plan,
            "linked": e["linked"],
            "gone": e["gone"],
            "changes": e["changes"],
        }

    entries = address_book(subject_id)
    return {
        "professional": [shown(e) for e in entries if e["contact"].role != "private"],
        "private": [shown(e) for e in entries if e["contact"].role == "private"],
        "roles": [{"key": key, "label": str(label)} for key, label in ROLES],
        "min_query": MIN_QUERY,
    }


_PAGE = spa.shell("contacts", gettext_lazy("Address book"))


@login_required
def index(request):
    """The address book is a page of the app (ADR-0162). A form posted here, as pages that have not moved do, acts
    the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _PAGE(request)
    if not act(request, request.POST):
        raise Http404
    return redirect("contacts:index")


index.spa_frame = "contacts"  # type: ignore[attr-defined]  # an address of the app (core.spa.routes)

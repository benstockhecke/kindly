"""
Pages for sharing (ADR-0014, ADR-0033): my shares (create, change, end),
as an invitation to an account or as a link with an access code. What is
shared with me: sharing/care.py. User area only (ADR-0012).

The person who shares never learns whether an email address has a kindly
account: the confirmation is the same either way.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta

from allauth.account.models import EmailAddress
from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import Max
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from core import spa
from core.reauth import reauthentication_required
from core.rls import ensure_subject
from sources import registry

from . import links, scope
from .context import claim_shares, email_hmac
from .domains import (
    CONSENT_VERSION,
    DOMAINS,
    ITEMS,
    PERMISSIONS,
    PRIVATE_ROLES,
    PROFESSIONAL_ROLES,
    RELATIVE_ROLES,
    ROLES,
    SHORT,
)
from .models import ACCOUNT, KINDS, LINK, MAX_CODE_ATTEMPTS, Share, ShareAccess, ShareRequest

DURATIONS = [
    ("30", gettext_lazy("30 days")),
    ("90", gettext_lazy("3 months")),
    ("365", gettext_lazy("1 year")),
    ("0", gettext_lazy("until I end it")),
]
LINK_DURATIONS = [
    ("1", gettext_lazy("1 day")),
    ("7", gettext_lazy("7 days")),
    ("30", gettext_lazy("30 days")),
    ("date", gettext_lazy("until a date I choose")),
]
MAX_LINK_DAYS = 90
# People close to the person: a link only, for a short time (ADR-0153), so that nobody follows and compares for long.
PRIVATE_LINK_DURATIONS = [("1", gettext_lazy("1 day")), ("7", gettext_lazy("7 days"))]
MAX_INVITATIONS_PER_DAY = 10
ACCESS_RESOLUTION = timedelta(hours=1)


def _people(subject_ids) -> dict:
    """subject id -> the account behind it (email, name, profession)."""
    User = get_user_model()
    return {u.subject_id: u for u in User.objects.filter(subject_id__in=[s for s in subject_ids if s])}


def _emails_by_subject(subject_ids) -> dict:
    return {k: u.email for k, u in _people(subject_ids).items()}


def shown_name(user) -> str:
    """The name the other side of a share sees (ADR-0040): a person's full
    name, never the nickname kindly greets them with; a professional's name
    as they gave it for others; else the email address."""
    if user.is_professional:
        return (user.first_name or "").strip() or user.mail_to
    return (user.official_name or "").strip() or user.mail_to  # a profile: the address of its sign-in (ADR-0154)


def describe(user) -> dict:
    """How a person appears to the other side of a share."""
    if user is None:
        return {}
    return {
        "name": shown_name(user),
        "email": user.mail_to,
        "professional": user.is_professional,
        "profession": user.get_profession_display() if user.profession else "",
        "organisation": user.organisation,
        "initials": _initials(user),
    }


def _initials(user) -> str:
    from accounts.picture import initials

    return initials(user)


def _labels():
    """(source, data type) -> readable names, from the adapters."""
    labels = {}
    for adapter in registry.all_adapters():
        for data_type in adapter.data_types.values():
            labels[(adapter.source, data_type.name)] = (adapter.label, data_type.label)
    return labels


def shares_overview(request) -> dict:
    """The person's shares for the API: active and ended, each as a card, and the open requests for a focus."""
    from django.utils import formats
    from django.utils.translation import ngettext, pgettext

    ensure_subject(request.user.subject_id)
    claim_shares(request.user)
    now = timezone.now()
    mine = list(Share.objects.filter(subject_id=request.user.subject_id).order_by("-created_at"))
    last_access = dict(
        ShareAccess.objects.filter(share__in=[s.pk for s in mine])
        .values("share_id")
        .annotate(last=Max("viewed_at"))
        .values_list("share_id", "last")
    )
    people = _people([s.grantee_id for s in mine])
    for s in mine:
        s.active = s.is_active(now)
        s.locked = s.failed_attempts >= MAX_CODE_ATTEMPTS
        s.person = describe(people.get(s.grantee_id))
        s.grantee_email = s.person.get("email")
        s.last_access = last_access.get(s.pk)
        s.domain_labels = [
            _("%(area)s (chosen values only)") % {"area": DOMAINS.get(d, d)}
            if d in s.limited_domains
            else DOMAINS.get(d, d)
            for d in s.domains
        ]
        s.item_labels = [ITEMS[i] for i in s.items if i in ITEMS]
        s.domain_chips = [
            {"short": SHORT.get(d, DOMAINS.get(d, d)), "long": DOMAINS.get(d, d), "limited": d in s.limited_domains}
            for d in s.domains
        ]
        s.paused_chips = [SHORT.get(d, d) for d in s.paused_domains]
        s.permission_labels = [PERMISSIONS[i] for i in s.items if i in PERMISSIONS]
    _teams(mine, people)
    asked = set(ShareRequest.objects.filter(share_id__in=[s.pk for s in mine]).values_list("share_id", flat=True))
    for s in mine:
        s.asked = s.pk in asked and s.active
    received = Share.objects.filter(grantee_id=request.user.subject_id, revoked_at__isnull=True).count()

    def when(moment):
        return formats.date_format(timezone.localtime(moment), "SHORT_DATETIME_FORMAT") if moment else ""

    def card(s) -> dict:
        person = s.person or {}
        if s.revoked_at:
            until = _("ended on %(t)s") % {
                "t": formats.date_format(timezone.localtime(s.revoked_at), "SHORT_DATE_FORMAT")
            }
        else:
            until = when(s.valid_until) or _("until you end it")
        note = ""
        if person.get("professional"):
            note = str(person.get("profession") or "") + (
                f", {person['organisation']}" if person.get("organisation") else ""
            )
        focus = len(s.focus or [])
        return {
            "id": s.pk,
            "label": s.label,
            "role": str(s.get_role_display()),
            "kind": s.kind,
            "state": "active" if s.active else "locked" if s.locked else "ended",
            "who": str(person.get("name") or ""),
            "who_note": note,  # the profession and practice: own statement, not checked
            "areas": [
                {"short": str(d["short"]), "long": str(d["long"]), "limited": d["limited"]} for d in s.domain_chips
            ],
            "paused": [str(d) for d in s.paused_chips],
            "sees": ", ".join(str(i) for i in s.item_labels),
            "may": ", ".join(str(i) for i in s.permission_labels),
            "team": list(s.team),
            "until": str(until),
            "focus": ngettext("%(n)s agreed value", "%(n)s agreed values", focus) % {"n": focus} if focus else "",
            "last_looked": when(s.last_access),
            "asked": s.asked,
        }

    return {
        "active": [card(s) for s in mine if s.active],
        "ended": [card(s) for s in mine if not s.active],
        "asked": [{"id": s.pk, "name": str((s.person or {}).get("name") or s.label)} for s in mine if s.asked],
        "received": ngettext("%(n)s person shares with you", "%(n)s people share with you", received) % {"n": received}
        if received
        else "",
        "care": reverse("care:index"),
        "may_label": pgettext("permission", "May"),
    }


# "Sharing" is a page of the app (ADR-0162; frontend/src/features/sharing); its data: sharing/api.py
_PAGE = spa.shell("sharing", _("Sharing"))
index = _PAGE


def _permissions(data, kind) -> list[str]:
    """What the other side may do besides reading (ADR-0046): accounts only."""
    return [p for p in PERMISSIONS if data.get(p)] if kind == ACCOUNT else []


def _document_choices(form, subject_id) -> None:
    """Kinds of documents and the person's documents to choose from (ADR-0044)."""
    from documents.models import CATEGORIES, Document

    form.fields["document_categories"].choices = CATEGORIES
    form.fields["documents"].choices = [
        (
            str(d.uid),
            f"{d.title} ({d.get_category_display()}{', ' + d.issued_on.strftime('%d.%m.%Y') if d.issued_on else ''})",
        )
        for d in Document.objects.filter(subject_id=subject_id).only("uid", "title", "category", "issued_on")
    ]


class ShareForm(forms.Form):
    role = forms.ChoiceField(label=gettext_lazy("Relation"), choices=[(k, v[0]) for k, v in ROLES.items()])
    kind = forms.ChoiceField(label=gettext_lazy("How"), choices=KINDS, widget=forms.RadioSelect, initial=ACCOUNT)
    label = forms.CharField(label=gettext_lazy("For whom (your note, e.g. a name)"), max_length=100)
    official_name = forms.CharField(
        label=gettext_lazy("Your full name"),
        max_length=120,
        help_text=gettext_lazy(
            "First and last name, so that the other side knows whose data it is. %(brand)s keeps it in your profile."
        ),
    )
    email = forms.EmailField(
        label=gettext_lazy("Their email address"),
        required=False,
        help_text=gettext_lazy(
            "%(brand)s sends an invitation. With an account already, the person sees the share when signing in."
        ),
    )
    domains = forms.MultipleChoiceField(
        label=gettext_lazy("Which areas"),
        choices=list(DOMAINS.items()),
        widget=forms.CheckboxSelectMultiple,
    )
    items = forms.MultipleChoiceField(
        label=gettext_lazy("What they see of them"),
        choices=list(ITEMS.items()),
        widget=forms.CheckboxSelectMultiple,
    )
    document_categories = forms.MultipleChoiceField(
        label=gettext_lazy("Documents of these kinds"), required=False, widget=forms.CheckboxSelectMultiple
    )
    documents = forms.MultipleChoiceField(
        label=gettext_lazy("Single documents"), required=False, widget=forms.CheckboxSelectMultiple
    )
    suggest_plan = forms.BooleanField(
        label=PERMISSIONS["suggest_plan"],
        required=False,
        help_text=gettext_lazy(
            "A suggestion waits in your calendar until you accept or decline it. They see only their own suggestions, "
            "never your other entries."
        ),
    )
    proxy = forms.BooleanField(
        label=PERMISSIONS["proxy"],
        required=False,
        help_text=gettext_lazy(
            "For a relative who looks after your health with you, e.g. with a power of attorney. "
            "They can switch into your %(brand)s and then see and enter everything you can, also your diary and notes, but "
            "never change your account, your shares or your sources. Every switch is in your security log. Only for "
            "relative accounts, not for professionals."
        ),
    )
    duration = forms.ChoiceField(
        label=gettext_lazy("For how long (invitation)"), choices=DURATIONS, widget=forms.RadioSelect, required=False
    )
    link_duration = forms.ChoiceField(
        label=gettext_lazy("For how long (link)"), choices=LINK_DURATIONS, widget=forms.RadioSelect, required=False
    )
    link_until = forms.DateField(
        label=gettext_lazy("Until (at most 90 days)"), required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    consent = forms.BooleanField(
        label=gettext_lazy(
            "I consent to this person reading the chosen areas of my health data until the share ends. "
            "I can end it at any time; they see only data, never my account or my settings."
        )
    )

    def __init__(self, *args, user, linked=None, role=None, **kwargs):
        super().__init__(*args, **kwargs)
        if role not in RELATIVE_ROLES:
            self.fields.pop("proxy")  # acting for a person: only a caring relative (ADR-0057, ADR-0153)
        if role in RELATIVE_ROLES:  # a relative account, never a link (ADR-0153)
            self.fields["kind"].choices = [(k, v) for k, v in KINDS if k == ACCOUNT]
        self.private = role in PRIVATE_ROLES
        if self.private:  # a link only, for at most a week (ADR-0153)
            self.fields["kind"].choices = [(k, v) for k, v in KINDS if k == LINK]
            self.fields["kind"].initial = LINK
            self.fields["link_duration"].choices = PRIVATE_LINK_DURATIONS
            self.fields.pop("link_until")
        self.user = user
        self.linked = linked  # a professional's account linked in the address book (UXP-03)
        _document_choices(self, user.subject_id)

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if email and EmailAddress.objects.filter(user=self.user, email__iexact=email).exists():
            raise forms.ValidationError(_("You cannot share with yourself."))
        return email

    def clean(self):
        data = super().clean()
        now = timezone.now()
        if data.get("role") in PRIVATE_ROLES and data.get("kind") != LINK:
            self.add_error("kind", _("With people close to you you share by link only, for a short time."))
            return data
        if data.get("role") in RELATIVE_ROLES and data.get("kind") != ACCOUNT:
            self.add_error("kind", _("A caring relative gets the share with a relative account."))
            return data
        if data.get("kind") == ACCOUNT:
            if not data.get("email") and not self.linked:
                self.add_error("email", _("Please enter the email address."))
            if data.get("duration") in (None, ""):
                self.add_error("duration", _("Please choose for how long."))
            else:
                days = int(data["duration"])
                data["valid_until"] = now + timedelta(days=days) if days else None
        elif data.get("kind") == LINK:
            choice = data.get("link_duration")
            if choice == "date":
                until = data.get("link_until")
                if (
                    until is None
                    or until <= timezone.localdate()
                    or (until - timezone.localdate()).days > MAX_LINK_DAYS
                ):
                    self.add_error("link_until", _("Please choose a day within the next 90 days."))
                else:
                    end = timezone.make_aware(datetime.combine(until + timedelta(days=1), time.min))
                    data["valid_until"] = end
            elif choice:
                data["valid_until"] = now + timedelta(days=int(choice))
            else:
                self.add_error("link_duration", _("Please choose for how long."))
        return data


def _invite(request, email: str, share: Share) -> None:
    """Tell the person about the share by email (ADR-0033): an invitation to
    create an account, or a note to sign in. The sharing person sees the same
    either way; admin accounts never receive shares."""
    from accounts import profiles
    from accounts.invitations import InvitationError, invite_user, notify_share
    from accounts.models import PROFESSIONAL, RELATIVE

    User = get_user_model()
    existing = User.objects.filter(email__iexact=email).first()
    sharer = shown_name(request.user)
    if existing is None:
        kind = RELATIVE if share.role in RELATIVE_ROLES else PROFESSIONAL  # never a personal account (ADR-0153)
        try:
            invite_user(
                request,
                email,
                account_type=kind,
                sharer=sharer,
                relation=share.get_role_display(),
                inviter=request.user,
            )
        except InvitationError:
            pass
    elif share.role in RELATIVE_ROLES:
        if (
            existing.is_staff
            or existing.is_superuser
            or existing.login_id is not None
            or existing.pk == profiles.login_of(request.user).pk
        ):
            return  # never an administration account, never oneself
        if not existing.is_relative:
            # the same address already signs in to a personal or professional account: the caring relative becomes
            # its second role behind the same sign-in (ADR-0154)
            profiles.create(existing, RELATIVE, request)
        notify_share(request, existing, sharer=sharer, role_switch=not existing.is_relative)
    elif existing.is_professional:
        notify_share(request, existing, sharer=sharer)  # only the kind of account that takes it (ADR-0153)


def _notify_linked(request, subject_id, share) -> None:
    from django.contrib.auth import get_user_model

    from accounts.invitations import notify_share

    found = get_user_model().objects.filter(subject_id=subject_id, is_staff=False, is_superuser=False).first()
    if found is not None:
        notify_share(request, found, sharer=shown_name(request.user))


ROLE_OF_CONTACT = {
    "psychotherapy": "therapist",
    "psychiatry": "doctor",
    "gp": "doctor",
    "specialist": "doctor",
    "clinic": "doctor",
    "lab": "doctor",
    "therapy": "therapist",
    "private": "friend",
}


def _contact(request):
    """A contact of the address book to share with (ADR-0043): its email and
    name prefill the form."""
    pk = request.GET.get("contact")
    if not (pk or "").isdigit():
        return None
    from contacts.views import address_book

    found = [e for e in address_book(request.user.subject_id) if e["contact"].pk == int(pk)]
    return found[0] if found else None


def _scope(share=None, post=None) -> list[dict]:
    """The finer choice of values per area (sharing/scope.py), as plain text for the API."""
    return [
        {
            "key": a["key"],
            "label": str(a["label"]),
            "limited": a["limited"],
            "values": [{"code": v["code"], "name": str(v["name"]), "checked": v["checked"]} for v in a["values"]],
        }
        for a in scope.options(share, post=post)
    ]


def relations() -> list[dict]:
    """With whom one can share (E2, ADR-0157): the relations in their groups; for the API."""
    from .roles import RELATIONS

    return [{"key": k, "name": str(r.name), "group": r.group} for k, r in RELATIONS.items()]


def _new_form(request, role, post=None) -> ShareForm:
    preset = ROLES.get(role, ROLES["friend"])
    contact = _contact(request)
    usual = bool(request.GET.get("usual"))
    return ShareForm(
        post,
        user=request.user,
        linked=contact["contact"].linked if contact else None,
        role=role,
        # nothing ticked in advance unless the person asks for the usual choice (UXP-14, Art. 25 (2)
        # GDPR); then the usual areas, but never the download
        initial={
            "role": role,
            "domains": preset[1] if usual else [],
            "items": ([i for i in preset[2] if i != "export"] if usual else ["values"]),
            "kind": LINK if role in PRIVATE_ROLES else ACCOUNT,
            **({"email": contact["email"], "label": contact["name"]} if contact else {}),
            "official_name": request.user.official_name,
            "duration": "0" if role in PROFESSIONAL_ROLES | RELATIVE_ROLES else "90",
            "link_duration": "7",
        },
    )


def contact_role(request) -> str:
    """The relation a contact of the address book suggests ("?contact=<id>"), or ""."""
    contact = _contact(request)
    if contact is not None and contact["contact"].role in ROLE_OF_CONTACT:
        return ROLE_OF_CONTACT[contact["contact"].role]
    return ""


def new_share_page(request, role, form=None, post=None) -> dict:
    """The form of a new share for the API: its fields as the form has them for this relation, the finer choice
    of values, and what is usual for the relation."""
    from core import formdesc

    preset = ROLES.get(role, ROLES["friend"])
    contact = _contact(request)
    return {
        "role": role,
        "role_name": str(preset[0]),
        "form": formdesc.describe(form or _new_form(request, role)),
        "scope": _scope(post=post),
        "usual": [str(DOMAINS[d]) for d in preset[1]],
        "usual_on": bool(request.GET.get("usual")),
        "linked": str(contact["name"]) if contact and contact["contact"].linked else "",
    }


def create_share(request, role, post) -> tuple[str, ShareForm]:
    """Create a share from the form: ("account" | "link", the form) when it is made, ("", the form with its
    errors) otherwise. A link and its code wait in the session to be shown exactly once (``created_link``)."""
    contact = _contact(request)
    linked = contact["contact"].linked if contact else None
    form = _new_form(request, role, post)
    limited, only = [], []
    if form.is_valid():
        limited, only, errors = scope.read(post, form.cleaned_data["domains"])
        for error in errors:
            form.add_error(None, error)
    if not form.is_valid():
        return "", form
    ensure_subject(request.user.subject_id)
    data = form.cleaned_data
    if data["official_name"].strip() != request.user.official_name:
        request.user.official_name = data["official_name"].strip()
        request.user.save(update_fields=["official_name"])
    if data["kind"] == ACCOUNT:
        today = timezone.now() - timedelta(days=1)
        if (
            Share.objects.filter(subject_id=request.user.subject_id, kind=ACCOUNT, created_at__gte=today).count()
            >= MAX_INVITATIONS_PER_DAY
        ):
            form.add_error(None, _("You have sent many invitations today. Please try again tomorrow."))
            return "", form
    common = {
        "subject_id": request.user.subject_id,
        "label": data["label"],
        "role": data["role"],
        "domains": sorted(data["domains"]),
        "items": [i for i in ITEMS if i in data["items"]] + _permissions(data, data["kind"]),
        "valid_until": data["valid_until"],
        "consent_version": CONSENT_VERSION,
        "kind": data["kind"],
        "limited_domains": limited,
        "only_values": only,
        # documents only with accounts, never by guest link (ADR-0044)
        "document_categories": data["document_categories"] if data["kind"] == ACCOUNT else [],
        "documents": data["documents"] if data["kind"] == ACCOUNT else [],
    }
    if data["kind"] == ACCOUNT and linked and not data["email"]:
        # UXP-03: to the professional's account linked in the address book. The person knows it exists
        # already (it is in the directory), so attaching it at once tells nothing new; the login address
        # stays hidden.
        share = Share.objects.create(grantee_id=linked, **common)
        _notify_linked(request, linked, share)
        messages.success(
            request, _("The share has been created. It goes to their %(brand)s account; they were told by email.")
        )
        return ACCOUNT, form
    if data["kind"] == ACCOUNT:
        # Attached to the person only when *they* sign in (claim_shares),
        # never here: that would tell the sharing person that an account exists.
        share = Share.objects.create(grantee_id=None, grantee_hmac=email_hmac(data["email"]), **common)
        _invite(request, data["email"], share)
        messages.success(
            request,
            _(
                "The share has been created and the person informed by email. They see it as "
                "soon as they are signed in to %(brand)s with this address."
            ),
        )
        return ACCOUNT, form
    token, code = links.new_token(), links.new_code()
    share = Share.objects.create(token_hash=links.token_hash(token), code_hash=links.hash_code(code), **common)
    # shown exactly once, on the next page
    request.session["sharing_new_link"] = {
        "id": share.pk,
        "url": request.build_absolute_uri(reverse("guest:enter", args=[token])),
        "code": links.readable(code),
    }
    return LINK, form


def _tell_errors(request, form) -> None:
    """What is wrong with a form that was sent without the app, as messages (the app shows them at the fields)."""
    for error in form.non_field_errors():
        messages.error(request, error)
    for name, errors in form.errors.items():
        if name in form.fields:
            for error in errors:
                messages.error(request, f"{form.fields[name].label}: {error}")


@login_required
@reauthentication_required
def new(request):
    """A new share: a page of the app. A form sent without the app is still taken (and answered by a redirect)."""
    role = request.GET.get("role") if request.GET.get("role") in ROLES else None
    if role is None and contact_role(request):
        return redirect(f"{reverse('sharing:new')}?role={contact_role(request)}&contact={request.GET['contact']}")
    if request.method != "POST":
        return _PAGE(request)
    role = role or request.POST.get("role")
    made, form = create_share(request, role, request.POST)
    if made == LINK:
        return redirect("sharing:link_created")
    if made:
        return redirect("sharing:index")
    _tell_errors(request, form)
    return redirect(f"{reverse('sharing:new')}?{request.GET.urlencode()}" if request.GET else reverse("sharing:new"))


new.spa_frame = "sharing"  # type: ignore[attr-defined]  # an address of the app (core.spa.routes)


def created_link(request) -> dict | None:
    """The link and the access code just made: handed out exactly once (for the API), then gone."""
    from django.utils import formats

    created = request.session.pop("sharing_new_link", None)
    if created is None:
        return None
    share = Share.objects.filter(pk=created["id"], subject_id=request.user.subject_id).first()
    until = share.valid_until if share else None
    return {
        "url": created["url"],
        "code": created["code"],
        "until": formats.date_format(timezone.localtime(until), "SHORT_DATETIME_FORMAT") if until else "",
    }


@login_required
def link_created(request):
    """The page that shows a new link once: the app's; without a link waiting there is nothing to show."""
    if "sharing_new_link" not in request.session:
        return redirect("sharing:index")
    return _PAGE(request)


link_created.spa_frame = "sharing"  # type: ignore[attr-defined]


class EditForm(forms.ModelForm):
    domains = forms.MultipleChoiceField(
        label=gettext_lazy("Which areas"), choices=list(DOMAINS.items()), widget=forms.CheckboxSelectMultiple
    )
    items = forms.MultipleChoiceField(
        label=gettext_lazy("What they see of them"), choices=list(ITEMS.items()), widget=forms.CheckboxSelectMultiple
    )
    document_categories = forms.MultipleChoiceField(
        label=gettext_lazy("Documents of these kinds"), required=False, widget=forms.CheckboxSelectMultiple
    )
    documents = forms.MultipleChoiceField(
        label=gettext_lazy("Single documents"), required=False, widget=forms.CheckboxSelectMultiple
    )
    suggest_plan = forms.BooleanField(
        label=PERMISSIONS["suggest_plan"],
        required=False,
        help_text=gettext_lazy(
            "A suggestion waits in your calendar until you accept or decline it. They see only their own suggestions, "
            "never your other entries."
        ),
    )
    proxy = forms.BooleanField(
        label=PERMISSIONS["proxy"],
        required=False,
        help_text=gettext_lazy(
            "For a relative who looks after your health with you, e.g. with a power of attorney. "
            "They can switch into your %(brand)s and then see and enter everything you can, also your diary and notes, but "
            "never change your account, your shares or your sources. Every switch is in your security log. Only for "
            "relative accounts, not for professionals."
        ),
    )

    class Meta:
        model = Share
        fields = ["label", "role", "domains", "items"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _document_choices(self, self.instance.subject_id)
        self.fields["document_categories"].initial = self.instance.document_categories
        self.fields["documents"].initial = [str(u) for u in self.instance.documents]
        self.fields["suggest_plan"].initial = "suggest_plan" in (self.instance.items or [])
        if self.instance.role not in RELATIVE_ROLES:
            self.fields.pop("proxy")  # acting for a person: only a caring relative (ADR-0153)
        else:
            self.fields["proxy"].initial = "proxy" in (self.instance.items or [])
        # a share stays in its group: professionals, a caring relative, or (by link) people close to the person;
        # so a long professional link does not become one for people close to the person (ADR-0153)
        group = next(g for g in (PRIVATE_ROLES, RELATIVE_ROLES, PROFESSIONAL_ROLES) if self.instance.role in g)
        self.fields["role"].choices = [(k, v[0]) for k, v in ROLES.items() if k in group]


def _own_open(request, pk) -> Share:
    share = Share.objects.filter(pk=pk, subject_id=request.user.subject_id, revoked_at__isnull=True).first()
    if share is None:
        raise Http404
    return share


def edit_page(request, pk, form=None, post=None) -> dict:
    """The form to change a share, for the API; with the agreed focus, which can be taken back."""
    from core import formdesc

    from . import focus as focus_rules

    share = _own_open(request, pk)
    focus_rows = focus_rules.describe(share.focus, focus_rules.concepts(), share) if share.focus else []
    return {
        "id": share.pk,
        "label": share.label,
        "account": share.kind == ACCOUNT,
        "form": formdesc.describe(form or EditForm(instance=share)),
        "scope": _scope(share, post=post),
        "focus": [{"name": str(r["name"]), "reason": str(r.get("reason") or "")} for r in focus_rows],
    }


def change_share(request, pk, post) -> tuple[bool, EditForm]:
    """Change a share from the form: (True, form) when stored, (False, the form with its errors) otherwise."""
    share = _own_open(request, pk)
    form = EditForm(post, instance=share)
    limited, only = [], []
    if form.is_valid():
        limited, only, errors = scope.read(post, form.cleaned_data["domains"])
        for error in errors:
            form.add_error(None, error)
    if not form.is_valid():
        return False, form
    share = form.save(commit=False)
    share.domains = sorted(form.cleaned_data["domains"])
    share.items = [i for i in ITEMS if i in form.cleaned_data["items"]] + _permissions(form.cleaned_data, share.kind)
    share.limited_domains, share.only_values = limited, only
    if share.kind == ACCOUNT:
        share.document_categories = form.cleaned_data["document_categories"]
        share.documents = form.cleaned_data["documents"]
    share.save(
        update_fields=[
            "label",
            "role",
            "domains",
            "items",
            "limited_domains",
            "only_values",
            "document_categories",
            "documents",
        ]
    )
    messages.success(request, _("Saved. From now on the person sees what you chose."))
    return True, form


@login_required
@reauthentication_required
def edit(request, pk):
    _own_open(request, pk)
    if request.method != "POST":
        return _PAGE(request)
    stored, form = change_share(request, pk, request.POST)
    if stored:
        return redirect("sharing:index")
    _tell_errors(request, form)
    return redirect("sharing:edit", pk)


edit.spa_frame = "sharing"  # type: ignore[attr-defined]


def end_share(request, pk) -> bool:
    """End a share now; False when it is not an open one of the person's."""
    updated = Share.objects.filter(pk=pk, subject_id=request.user.subject_id, revoked_at__isnull=True).update(
        revoked_at=timezone.now()
    )
    if updated:
        messages.success(request, _("The share has been ended. The person can no longer read your data."))
    return bool(updated)


@login_required
@require_POST
@reauthentication_required
def revoke(request, pk):
    end_share(request, pk)
    return redirect("sharing:index")


def _own_active(request, pk) -> Share:
    share = Share.objects.filter(pk=pk, subject_id=request.user.subject_id, revoked_at__isnull=True).first()
    if share is None or not share.is_active(timezone.now()):
        raise Http404
    return share


def request_page(request, pk) -> dict | None:
    """A professional's request for a focus (ADR-0036), for the API: every value with its reason; values outside
    the shared areas would open their area. None when nothing is asked."""
    from . import focus as focus_rules

    share = _own_active(request, pk)
    asked = ShareRequest.objects.filter(share_id=share.pk).first()
    if asked is None:
        return None
    who = describe(_people([share.grantee_id]).get(share.grantee_id))
    rows = focus_rules.describe(asked.focus, focus_rules.concepts(), share)
    note = ""
    if who.get("professional"):
        note = str(who.get("profession") or "") + (f", {who['organisation']}" if who.get("organisation") else "")
    return {
        "name": str(who.get("name") or share.label),
        "who_note": note,
        "opens": sorted({str(r["opens_label"]) for r in rows if r["opens"]}),
        "rows": [
            {
                "code": r["code"],
                "name": str(r["name"]),
                "reason": str(r.get("reason") or ""),
                "area": str(r["area"]),
                "opens": bool(r["opens"]),
                "adds": bool(r.get("adds")),
            }
            for r in rows
        ],
    }


def decide(request, pk, approve: bool, keep, only) -> bool:
    """The sharing person decides on a request for a focus: approve the kept values (those of ``only`` open their
    area for themselves alone) or decline. False when there is nothing to decide or nothing was kept."""
    from . import focus as focus_rules

    share = _own_active(request, pk)
    asked = ShareRequest.objects.filter(share_id=share.pk).first()
    if asked is None:
        messages.info(request, _("There is no open request for this share."))
        return False
    if not approve:
        asked.delete()
        messages.success(request, _("Declined. Nothing changes in what you share."))
        return True
    keep = set(keep)
    if not keep:
        messages.error(request, _("Keep at least one value, or decline the request."))
        return False
    opened = focus_rules.approve(share, asked.focus, keep, focus_rules.concepts(), only=set(only))
    share.save(update_fields=["focus", "domains", "limited_domains", "only_values"])
    asked.delete()
    messages.success(
        request,
        _("Approved. From now on the person sees this focus first.")
        + (
            " " + _("Newly shared areas: %(areas)s.") % {"areas": ", ".join(str(DOMAINS[d]) for d in opened)}
            if opened
            else ""
        ),
    )
    return True


@login_required
@reauthentication_required
def decide_request(request, pk):
    share = _own_active(request, pk)
    if not ShareRequest.objects.filter(share_id=share.pk).exists():
        messages.info(request, _("There is no open request for this share."))
        return redirect("sharing:index")
    if request.method != "POST":
        return _PAGE(request)
    approve = request.POST.get("decision") == "approve"
    if decide(request, pk, approve, request.POST.getlist("keep"), request.POST.getlist("only")):
        return redirect("sharing:index")
    return redirect("sharing:request", pk)


decide_request.spa_frame = "sharing"  # type: ignore[attr-defined]


def reset_focus(request, pk) -> None:
    """Take an approved focus back: the role's usual one applies again (the areas stay as they are)."""
    share = _own_active(request, pk)
    share.focus = []
    share.save(update_fields=["focus"])
    messages.success(request, _("The agreed focus was taken back."))


@login_required
@require_POST
@reauthentication_required
def focus_reset(request, pk):
    reset_focus(request, pk)
    return redirect("sharing:edit", pk)


def people_names(subject_ids) -> dict:
    """core.contributions.people_names: subject id -> the name shown."""
    return {k: shown_name(u) for k, u in _people(subject_ids).items()}


def session_notes(user) -> dict:
    """core.contributions.session_notes (ADR-0051)."""
    from .notes import listed

    targets = note_targets(user)
    return {"note_targets": targets, "my_notes": listed([s.pk for s, _name in targets], limit=5) if targets else []}


def note_targets(user) -> list:
    """(share, name) of the person's active account shares: whom they can
    leave a note (ADR-0051)."""
    now = timezone.now()
    shares = sorted(
        (
            s
            for s in Share.objects.filter(subject_id=user.subject_id, kind=ACCOUNT, grantee__isnull=False)
            if s.is_active(now)
        ),
        key=lambda s: s.label.lower(),
    )  # the label is encrypted (DA-14)
    people = _people([s.grantee_id for s in shares])
    return [(s, describe(people.get(s.grantee_id)).get("name") or s.label) for s in shares]


def leave_note(request, share_id, text: str) -> bool:
    """A note for the next session (ADR-0051) to one of the person's active account shares; what there is to say
    goes to the messages. For the page and the API (sharing/api.py)."""
    from . import notes

    share = Share.objects.filter(pk=share_id, subject_id=request.user.subject_id, kind=ACCOUNT).first()
    text = (text or "").strip()
    if share is None or not share.is_active(timezone.now()) or not text:
        messages.error(request, _("Please choose for whom and write something."))
        return False
    notes.add(share, text)
    messages.success(request, _("The note is there for them. Nobody has to answer it."))
    return True


def drop_note(request, pk) -> bool:
    """Takes one of the person's own notes back; False when it is not theirs."""
    from .models import ShareNote

    deleted, _rows = ShareNote.objects.filter(subject_id=request.user.subject_id, pk=pk).delete()
    return bool(deleted)


@login_required
@require_POST
def note(request):
    """Write or delete a note for the next session (ADR-0051)."""
    target = request.POST.get("next") or reverse("people")
    target = target if url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}) else "/"
    if request.POST.get("delete"):
        drop_note(request, request.POST["delete"])
    else:
        leave_note(request, request.POST.get("share"), request.POST.get("text") or "")
    return redirect(target)


def _teams(shares, people) -> None:
    """For each active share with a professional in a practice: the
    colleagues the person does not share with yet (ADR-0057)."""
    from accounts.practices import colleagues

    shared = {s.grantee_id for s in shares if s.active}
    for s in shares:
        s.team = []
        user = people.get(s.grantee_id)
        if s.active and s.kind == ACCOUNT and user is not None and user.is_professional:
            s.team = [shown_name(c) for c in colleagues(user) if c.subject_id not in shared]


def share_with_team(request, pk) -> None:
    """Share with the colleagues of a practice too: one share each, with the same settings (ADR-0057)."""
    from accounts.practices import colleagues

    share = Share.objects.filter(pk=pk, subject_id=request.user.subject_id, kind=ACCOUNT).first()
    if share is None or not share.is_active(timezone.now()):
        raise Http404
    grantee = _people([share.grantee_id]).get(share.grantee_id)
    if grantee is None or not grantee.is_professional:
        raise Http404
    shared = set(
        Share.objects.filter(subject_id=request.user.subject_id, revoked_at__isnull=True).values_list(
            "grantee_id", flat=True
        )
    )
    added = []
    for colleague in colleagues(grantee):
        if colleague.subject_id in shared:
            continue
        copy = Share.objects.create(
            subject_id=share.subject_id,
            kind=ACCOUNT,
            grantee_id=colleague.subject_id,
            # only the sharing person's own label: the colleague's name stays in the accounts database (DA-14);
            # lists show it from there (describe)
            grantee_hmac=email_hmac(colleague.email),
            label=share.label,
            role=share.role,
            domains=share.domains,
            items=share.items,
            limited_domains=share.limited_domains,
            only_values=share.only_values,
            document_categories=share.document_categories,
            documents=share.documents,
            valid_until=share.valid_until,
            consent_version=CONSENT_VERSION,
        )
        _invite(request, colleague.email, copy)
        added.append(shown_name(colleague))
    if added:
        messages.success(
            request, _("Shared with %(names)s as well, with the same settings.") % {"names": ", ".join(added)}
        )


@login_required
@require_POST
@reauthentication_required
def team(request, pk):
    share_with_team(request, pk)
    return redirect("sharing:index")

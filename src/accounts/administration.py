"""
kindly's administration (ADR-0012): the everyday tasks of admins in kindly's
own look, instead of Django's generic admin.

* Overview: accounts at a glance, security settings.
* Users: list and search, invite, and per account: resend the invitation,
  lock/unlock, sign out all sessions, remove the second factor (lost phone,
  docs/asvs-l2.md 6.4.4), administration account yes/no, delete.
* Security settings.

Access: administration accounts only (``is_staff``), each action also needs
the matching Django permission (superusers have all). Every change needs a
fresh login and is written to Django's change history (``LogEntry``), the
same one the technical administration (Django admin, /admin/) uses. Admins
never see health data here: the data database is separated by pseudonym
and Row-Level Security (ADR-0008).
"""

from __future__ import annotations

from datetime import date, timedelta
from functools import wraps

from allauth.account.decorators import reauthentication_required
from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.usersessions.models import UserSession
from django import forms
from django.contrib import messages
from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy, gettext_noop
from django.views.decorators.http import require_POST

from core.administration import administration, history, paginate, tabs

from . import audit, invite_links
from .data import delete_account, finish_deletion
from .invitations import InvitationError, invitation_url, invite_user, send_invitation
from .models import ADMIN, AccountNote, AdminRole, InviteLink, RoleExpiry, SecurityEvent, SecurityPolicy, User
from .policy import current as current_policy
from .roles import ADMIN_PERMISSION_CODES, ADMIN_PERMISSIONS, AREAS, PREDEFINED_ROLES, SENSITIVE, permission_objects
from .sessions import end_outside_access
from .system import worker_status

SECOND_FACTORS = [Authenticator.Type.TOTP, Authenticator.Type.WEBAUTHN]


# Change-history wording -> security log event (ADR-0013).
EVENTS = {
    "invited": "invited",
    "invitation resent": "invited",
    "locked": "locked",
    "unlocked": "unlocked",
    "sessions ended": "sessions_ended",
    "second factor removed after identity check": "mfa_removed",
    "password reset link sent after identity check": "password_reset_sent",
    "made administration account": "type_changed",
    "made user account": "type_changed",
    "deleted": "deleted",
}


# What the change history shows for the wording it stores (ADR-0141, E6): the stored words stay as they are,
# machine-readable; only the display is translated. Unknown wording is shown unchanged.
CHANGE_TEXTS = {
    "invited": gettext_noop("invited"),
    "invitation resent": gettext_noop("invitation sent again"),
    "locked": gettext_noop("locked"),
    "unlocked": gettext_noop("unlocked"),
    "sessions ended": gettext_noop("sessions signed out"),
    "password reset link sent after identity check": gettext_noop(
        "link for a new password sent after checking the identity"
    ),
    "second factor removed after identity check": gettext_noop("second factor removed after identity check"),
    "made administration account": gettext_noop("made an administration account"),
    "made user account": gettext_noop("made a user account"),
    "deleted": gettext_noop("deleted"),
    "deletion finished": gettext_noop("deletion finished"),
    "professional account approved": gettext_noop("professional account approved"),
    "professional account rejected": gettext_noop("professional account rejected"),
    "professional approval withdrawn": gettext_noop("approval of the professional account withdrawn"),
    "note added": gettext_noop("note added"),
}


def change_text(entry) -> str:
    message = entry.change_message or ""
    if message in CHANGE_TEXTS:
        return _(CHANGE_TEXTS[message])
    if message.startswith("roles until: "):
        rest = message.removeprefix("roles until: ")
        if rest == "none":
            return _("roles without an end")
        parts = []
        for part in rest.split(", "):
            name, _sep, day = part.rpartition(" until ")
            try:
                shown = date_format(date.fromisoformat(day), "SHORT_DATE_FORMAT")
            except ValueError:
                shown = day
            parts.append(_("%(role)s until %(day)s") % {"role": name, "day": shown})
        return _("roles for a time: %(roles)s") % {"roles": ", ".join(parts)}
    if message.startswith("roles: "):
        roles = message.removeprefix("roles: ")
        roles = _("no role") if roles == "none" else roles.replace(" + all permissions", " + " + _("owner"))
        return _("roles: %(roles)s") % {"roles": roles}
    return entry.get_change_message() or message


def log(request, obj, flag, message: str) -> None:
    """Django's change history, and the security log of the account concerned."""
    history(request, obj, flag, message)
    if isinstance(obj, User) and message in EVENTS:
        audit.record(request, EVENTS[message], obj, actor=request.user, detail=message)


def end_sessions(user, keep_request=None) -> int:
    ended = 0
    for session in UserSession.objects.filter(user=user):
        if keep_request is not None and session.session_key == keep_request.session.session_key:
            continue
        session.end()
        ended += 1
    end_outside_access(user)
    return ended


# --- Overview ---------------------------------------------------------------------------


@administration()
def overview(request):
    """A work list (ADR-0152, E3): what has to be dealt with now, what comes up soon, then the state."""
    users = User.objects.all()
    counts = {
        "accounts": users.filter(is_staff=False, is_superuser=False).count(),
        "admins": users.filter(Q(is_staff=True) | Q(is_superuser=True)).count(),
        # each tile counts what its list shows (VER-11, AP2)
        "invited": users.filter(_status_filter("invited")).count(),
        "locked": users.filter(_status_filter("locked")).count(),
        "professionals_waiting": users.filter(account_type="professional", review="pending").count(),
        # an invited account without a password cannot have a factor yet
        "without_mfa": users.filter(_status_filter("no_factor")).count(),
    }
    day = timezone.now() - timedelta(days=1)
    recent = SecurityEvent.objects.filter(at__gte=day)
    counts["failed_passwords_24h"] = recent.filter(kind=SecurityEvent.Kind.LOGIN_FAILED).count()
    counts["failed_codes_24h"] = recent.filter(kind=SecurityEvent.Kind.MFA_FAILED).count()
    # An administration account without any right sees an almost empty menu;
    # say so instead of leaving it to guess (ADR-0075).
    no_rights = not request.user.is_superuser and not request.user.get_all_permissions() & {
        code for code in ADMIN_PERMISSION_CODES
    }
    from core import medical
    from sources import pause

    from . import attention, system

    items = attention.collect(request)
    on, allowed = medical.central()
    return render(
        request,
        "administration/overview.html",
        {
            "counts": counts,
            "policy": current_policy(),
            "worker": worker_status(),
            "no_rights": no_rights,
            "now": [i for i in items if i.level == attention.NOW],
            "soon": [i for i in items if i.level == attention.SOON],
            "release": system.release(),
            "medical": {"on": on, "allowed": allowed},
            "paused": len(pause.paused()),
        },
    )


@administration("accounts.view_securityevent")
def security_log(request):
    events = SecurityEvent.objects.select_related("user", "actor")
    kind = request.GET.get("kind", "")
    query = request.GET.get("q", "").strip()
    if kind in SecurityEvent.Kind.values:
        events = events.filter(kind=kind)
    if query:
        events = events.filter(user__email__icontains=query)
        from .audit_log import viewed

        viewed(request, "security_log", "searched for an account")  # ADR-0148
    listed = paginate(request, events)
    failed = [
        ("login_failed", SecurityEvent.Kind.LOGIN_FAILED.label),
        ("mfa_failed", SecurityEvent.Kind.MFA_FAILED.label),
    ]
    return render(
        request,
        "administration/security_log.html",
        {
            "events": listed["page_obj"].object_list,
            **listed,
            "kinds": SecurityEvent.Kind.choices,
            "kind": kind,
            "query": query,
            "tabs": tabs(
                request,
                "kind",
                [("", _("all"), None)] + [(k, label, None) for k, label in failed],
                kind if kind in ("login_failed", "mfa_failed") else ("" if not kind else None),
            ),
        },
    )


# --- Users ------------------------------------------------------------------------------


# --- Users: overview for operation and support (ADR-0076) ------------------------------------
# Only what running kindly needs: who, what kind of account, whether it can
# sign in, how it came, when it was last used. Nothing about health, modules
# or sources (those would point to illnesses).

STATUSES = {
    "active": gettext_lazy("active"),
    "unconfirmed": gettext_lazy("email not confirmed"),
    "invited": gettext_lazy("invited, no password yet"),
    "locked": gettext_lazy("locked"),
    "deletion": gettext_lazy("being deleted"),
}
KINDS = {
    "person": gettext_lazy("Personal account"),
    "professional": gettext_lazy("Professional account"),
    "relative": gettext_lazy("Relative account"),
    "admin": gettext_lazy("Administration"),
}
ORDERS = {"email": "email", "joined": "-date_joined", "login": "-last_login"}


def user_status(u) -> str:
    if u.deletion_requested_at:
        return "deletion"
    if not u.is_active:
        return "locked"
    if not u.has_usable_password():
        return "invited"
    if not getattr(u, "confirmed", True):
        return "unconfirmed"
    return "active"


def _status_filter(status: str) -> Q:
    return {
        "deletion": Q(deletion_requested_at__isnull=False),
        "locked": Q(is_active=False, deletion_requested_at__isnull=True),
        "invited": Q(is_active=True, password__startswith="!"),
        "unconfirmed": Q(is_active=True, deletion_requested_at__isnull=True)
        & ~Q(password__startswith="!")
        & ~Q(pk__in=EmailAddress.objects.filter(verified=True).values("user_id")),
        "active": Q(is_active=True, deletion_requested_at__isnull=True)
        & ~Q(password__startswith="!")
        & Q(pk__in=EmailAddress.objects.filter(verified=True).values("user_id")),
        # not a status of its own: active accounts with a password but without a second factor (the overview's tile)
        "no_factor": Q(is_active=True)
        & ~Q(password__startswith="!")
        & ~Q(pk__in=Authenticator.objects.filter(type__in=SECOND_FACTORS).values("user_id")),
    }.get(status, Q())


def _kind_filter(kind: str) -> Q:
    return Q(account_type=kind) if kind in ("admin", "professional", "person", "relative") else Q()


def how_invited(users) -> dict:
    """{user pk: (way, detail)}: by invitation link (its name), personally
    by an administration account (from the change history), or by sign-up."""
    from .models import InviteLinkUse

    ids = [u.pk for u in users]
    found = {
        use.user_id: ("link", use.link) for use in InviteLinkUse.objects.filter(user_id__in=ids).select_related("link")
    }
    for entry in LogEntry.objects.filter(
        content_type__model="user", object_id__in=[str(i) for i in ids], action_flag=ADDITION, change_message="invited"
    ).select_related("user"):
        found.setdefault(int(entry.object_id), ("personal", entry.user))
    return found


@administration("accounts.view_user")
def user_list(request):
    query = request.GET.get("q", "").strip()
    kind, status, link = request.GET.get("kind", ""), request.GET.get("status", ""), request.GET.get("link", "")
    order = request.GET.get("order", "email")
    users = User.objects.all()
    if query:
        users = users.filter(Q(email__icontains=query) | Q(first_name__icontains=query))
    users = users.filter(_kind_filter(kind)).filter(_status_filter(status))
    if link == "personal":
        users = users.filter(
            invite_link_use__isnull=True,
            pk__in=LogEntry.objects.filter(
                content_type__model="user", action_flag=ADDITION, change_message="invited"
            ).values("object_id"),
        )
    elif link.isdigit():
        users = users.filter(invite_link_use__link_id=int(link))
    users = (
        users.annotate(
            factors=Count("authenticator", filter=Q(authenticator__type__in=SECOND_FACTORS), distinct=True),
            confirmed=Exists(EmailAddress.objects.filter(user=OuterRef("pk"), verified=True)),
            reports=Count("feedback", distinct=True),
        )
        .select_related("login")
        .prefetch_related("groups")
        .order_by(ORDERS.get(order, "email"), "email")
    )
    listed = paginate(request, users)
    users = list(listed["page_obj"].object_list)
    ways = how_invited(users)
    for u in users:
        u.status = user_status(u)
        u.status_label = STATUSES[u.status]
        u.way = ways.get(u.pk)
    everyone = User.objects.all()
    week = timezone.now() - timedelta(days=7)
    figures = {
        "all": everyone.count(),
        "people": everyone.filter(_kind_filter("person")).count(),
        "professionals": everyone.filter(_kind_filter("professional")).count(),
        "active_week": everyone.filter(last_login__gte=week).count(),
        "invited": everyone.filter(_status_filter("invited")).count(),
        "unconfirmed": everyone.filter(_status_filter("unconfirmed")).count(),
        "by_link": everyone.filter(invite_link_use__isnull=False).count(),
    }
    # the filter bar: the states as tabs with their number (ADR-0152, AP4)
    states = [("", gettext_lazy("all"), figures["all"])] + [
        (key, label, everyone.filter(_status_filter(key)).count())
        for key, label in [*STATUSES.items(), ("no_factor", gettext_lazy("without a second factor"))]
    ]
    return render(
        request,
        "administration/users.html",
        {
            "users": users,
            **listed,
            "query": query,
            "kind": kind,
            "status": status,
            "link": link,
            "order": order,
            "tabs": tabs(request, "status", states, status),
            "kinds": KINDS.items(),
            "links": InviteLink.objects.order_by("-created_at"),
            "figures": figures,
            "filtered": bool(query or kind or link or order != "email"),
        },
    )


class InviteForm(forms.Form):
    email = forms.EmailField(label=gettext_lazy("Email address"))
    delivery = forms.ChoiceField(
        label=gettext_lazy("How should the invitation reach the person?"),
        widget=forms.RadioSelect,
        initial="mail",
        required=False,
        choices=[
            ("mail", gettext_lazy("%(brand)s sends it by email")),
            ("link", gettext_lazy("Show me the link, I pass it on myself (messenger, in person)")),
        ],
    )
    is_staff = forms.BooleanField(
        label=gettext_lazy("Administration account (for administration only, MFA required)"),
        required=False,
    )


@administration("accounts.invite_user")
@reauthentication_required
def user_invite(request):
    form = InviteForm(request.POST or None)
    if not request.user.is_superuser:
        del form.fields["is_staff"]  # only accounts with all permissions create administration accounts
    if request.method == "POST" and form.is_valid():
        by_mail = form.cleaned_data.get("delivery") != "link"
        try:
            user = invite_user(
                request, form.cleaned_data["email"], is_staff=form.cleaned_data.get("is_staff", False), send=by_mail
            )
        except InvitationError:
            form.add_error("email", _("An account with this email address already exists."))
        else:
            if user.is_profile:  # a caring relative's own area, behind their sign-in (ADR-0154)
                log(request, user.login, CHANGE, "own area added")
                messages.success(
                    request,
                    _(
                        "This address signs in as a caring relative. It now has its own area "
                        "as a second role behind the same sign-in."
                    ),
                )
                return redirect("administration:user", user.login_id)
            log(request, user, ADDITION, "invited")
            if not by_mail:
                return _show_personal_link(request, user)
            messages.success(request, _("Invitation sent to %(email)s.") % {"email": user.email})
            return redirect("administration:user", user.pk)
    return render(request, "administration/invite.html", {"form": form})


def _show_personal_link(request, user):
    """The set-password link of a personal invitation, shown once (not
    stored anywhere; a new one can be made at any time)."""
    return render(
        request, "administration/invitation_link_shown.html", {"person": user, "url": invitation_url(request, user)}
    )


def out_of_reach(actor, person) -> bool:
    """Admin accounts are managed only by accounts with all permissions (ADR-0141, E2): roles have no ranking,
    so without this a support account could lock, weaken or, while invited, take over one with more rights."""
    return (person.is_staff or person.is_superuser) and not actor.is_superuser


@administration("accounts.invite_user")
@require_POST
@reauthentication_required
def user_invitation_link(request, pk):
    person = get_object_or_404(User, pk=pk)
    if person.has_usable_password() or person.pk == request.user.pk:
        messages.error(request, _("This account already has a password."))
        return redirect("administration:user", pk)
    if out_of_reach(request.user, person):
        raise PermissionDenied
    if not person.is_active:  # VER-13: the password could be set, but signing in would fail
        messages.error(request, _("This account is locked. Unlock it first."))
        return redirect("administration:user", pk)
    log(request, person, CHANGE, "invitation resent")
    return _show_personal_link(request, person)


# --- Invitation links (ADR-0073) -------------------------------------------------------------


class InviteLinkForm(forms.ModelForm):
    days = forms.IntegerField(label=gettext_lazy("valid for (days)"), min_value=1, max_value=90, initial=14)

    class Meta:
        model = InviteLink
        fields = ["label", "account_type", "max_uses"]


# Looking needs no fresh password (ADR-0152, VUI-10): the list shows no link; "Show link" and creating one ask.
@administration("accounts.invite_user")
def invitations(request):
    now = timezone.now()
    links = [
        {"link": link, "state": link.state(now)}
        for link in InviteLink.objects.select_related("created_by").annotate(accounts_count=Count("accounts"))
    ]
    waiting = User.objects.filter(password__startswith="!", is_active=True).order_by("-date_joined")
    return render(request, "administration/invitations.html", {"links": links, "waiting": waiting})


@administration("accounts.invite_user")
@reauthentication_required
def invitation_new(request):
    """A new invitation link, on a page of its own (AP4)."""
    form = InviteLinkForm(request.POST or None, initial={"max_uses": 1, "days": 14})
    if request.method == "POST" and form.is_valid():
        link = form.save(commit=False)
        link.expires_at = timezone.now() + timedelta(days=form.cleaned_data["days"])
        link.created_by = request.user
        link.save()
        log(request, link, ADDITION, "invitation link created")
        messages.success(request, _("Invitation link created. Copy it and pass it on."))
        return _show_link(request, link)
    return render(request, "administration/invitation_new.html", {"form": form})


def _show_link(request, link):
    return render(
        request, "administration/invitation_link_shown.html", {"link": link, "url": invite_links.url(request, link)}
    )


@administration("accounts.invite_user")
@require_POST
@reauthentication_required
def invitation_link(request, pk):
    """An invitation link to copy, only after a fresh password (it lets people sign up)."""
    link = get_object_or_404(InviteLink, pk=pk)
    if not link.usable():
        messages.error(request, _("This link no longer works."))
        return redirect("administration:invitation", pk)
    return _show_link(request, link)


@administration("accounts.view_user")
def invitation_detail(request, pk):
    """One invitation link and the accounts created with it (ADR-0076)."""
    link = get_object_or_404(InviteLink.objects.select_related("created_by"), pk=pk)
    users = list(
        User.objects.filter(invite_link_use__link=link)
        .annotate(
            factors=Count("authenticator", filter=Q(authenticator__type__in=SECOND_FACTORS), distinct=True),
        )
        .select_related("invite_link_use")
        .order_by("-date_joined")
    )
    confirmed = set(EmailAddress.objects.filter(user__in=users, verified=True).values_list("user_id", flat=True))
    for u in users:
        u.confirmed = u.pk in confirmed
        u.status = user_status(u)
        u.status_label = STATUSES[u.status]
    return render(
        request,
        "administration/invitation.html",
        {
            "link": link,
            "state": link.state(),
            "users": users,
            "may_show": link.usable() and request.user.has_perm("accounts.invite_user"),
        },
    )


@administration("accounts.invite_user")
@require_POST
@reauthentication_required
def invitation_revoke(request, pk):
    link = get_object_or_404(InviteLink, pk=pk)
    if not link.revoked_at:
        link.revoked_at = timezone.now()
        link.save(update_fields=["revoked_at"])
        log(request, link, CHANGE, "invitation link withdrawn")
        messages.success(request, _("The link no longer works. Accounts already created with it stay."))
    return redirect("administration:invitations")


@administration("accounts.view_user")
def user_detail(request, pk):
    person = get_object_or_404(User, pk=pk)
    from .audit_log import viewed

    viewed(request, f"user:{person.pk}")
    factors = list(Authenticator.objects.filter(user=person, type__in=SECOND_FACTORS))
    from feedback.models import Feedback

    person.confirmed = EmailAddress.objects.filter(user=person, verified=True).exists()
    context = {
        "person": person,
        "status": STATUSES[user_status(person)],
        "status_key": user_status(person),
        "way": how_invited([person]).get(person.pk),
        "reports": Feedback.objects.filter(user=person).count(),
        "is_self": person.pk == request.user.pk,
        "invited": not person.has_usable_password(),
        "verified": EmailAddress.objects.filter(user=person, verified=True).exists(),
        "factors": factors,
        "has_recovery_codes": Authenticator.objects.filter(
            user=person, type=Authenticator.Type.RECOVERY_CODES
        ).exists(),
        "sessions": UserSession.objects.filter(user=person).count(),
        "events": SecurityEvent.objects.filter(user=person).select_related("actor")[:15],
        "roles": _ordered_roles(AdminRole.objects.select_related("group")),
        "roles_changed": SecurityEvent.objects.filter(user=person, kind=SecurityEvent.Kind.ROLES_CHANGED)
        .select_related("actor")
        .first(),
        "member_of": set(person.groups.values_list("pk", flat=True)),
        "until": {g: d.isoformat() for g, d in RoleExpiry.objects.filter(user=person).values_list("group_id", "until")},
        "today": timezone.localdate().isoformat(),
        "notes": AccountNote.objects.filter(user=person)[:50],
        "can_note": request.user.has_perm("accounts.add_accountnote") and not out_of_reach(request.user, person),
        "history": [
            (e, change_text(e))
            for e in LogEntry.objects.filter(content_type__model="user", object_id=str(person.pk))
            .select_related("user")
            .order_by("-action_time")[:10]
        ],
    }
    context["can"] = offered(request.user, person, context)
    return render(request, "administration/user.html", context)


def offered(actor, person, context) -> dict:
    """The actions the account page offers: only those the actor may carry out (VER-09). The server checks
    each one again (user_action)."""
    is_self = person.pk == actor.pk
    reach = not out_of_reach(actor, person)
    other = reach and not is_self
    being_deleted = bool(person.deletion_requested_at)
    can = {
        "invite": other and context["invited"] and person.is_active and actor.has_perm("accounts.invite_user"),
        "invite_locked": other
        and context["invited"]
        and not person.is_active
        and actor.has_perm("accounts.invite_user"),
        "end_sessions": (is_self or reach) and actor.has_perm("accounts.end_user_sessions"),
        "lock": other and person.is_active and actor.has_perm("accounts.lock_user"),
        "unlock": other and not person.is_active and not being_deleted and actor.has_perm("accounts.lock_user"),
        "finish_deletion": other and being_deleted and actor.is_superuser,
        "password_reset": other
        and person.is_active
        and not being_deleted
        and person.has_usable_password()
        and actor.has_perm("accounts.send_password_reset"),
        "remove_factor": other
        and (context["factors"] or context["has_recovery_codes"])
        and actor.has_perm("accounts.remove_second_factor"),
        "withdraw": not is_self and person.professional_approved and actor.has_perm("accounts.review_professional"),
        "delete": other and actor.is_superuser and not being_deleted,
    }
    can["any"] = any(can.values())
    return can


ACTIONS = {
    # name: (permission, allowed on own account, needs explicit confirmation, only with all permissions)
    "resend_invitation": ("accounts.invite_user", False, False, False),
    "lock": ("accounts.lock_user", False, False, False),
    "unlock": ("accounts.lock_user", False, False, False),
    "end_sessions": ("accounts.end_user_sessions", True, False, False),
    "remove_second_factor": ("accounts.remove_second_factor", False, True, False),
    "send_password_reset": ("accounts.send_password_reset", False, True, False),
    "delete": ("accounts.delete_user", False, True, True),
    "finish_deletion": ("accounts.delete_user", False, True, True),
}


@administration()
@require_POST
@reauthentication_required
def user_action(request, pk, action):
    if action not in ACTIONS:
        raise PermissionDenied
    permission, on_self, needs_confirmation, full_only = ACTIONS[action]
    if (permission and not request.user.has_perm(permission)) or (full_only and not request.user.is_superuser):
        raise PermissionDenied
    person = get_object_or_404(User, pk=pk)
    if person.pk == request.user.pk and not on_self:
        messages.error(request, _("This is not possible for your own account."))
        return redirect("administration:user", pk)
    if needs_confirmation and request.POST.get("confirm") != "yes":
        messages.error(request, _("Please confirm the action first."))
        return redirect("administration:user", pk)
    if out_of_reach(request.user, person) and person.pk != request.user.pk:
        raise PermissionDenied  # admin accounts are only managed with all permissions (ADR-0141, E2)

    if action == "resend_invitation":
        if person.has_usable_password():
            messages.error(request, _("This account already has a password."))
        elif not person.is_active:
            messages.error(request, _("This account is locked. Unlock it first."))
        else:
            send_invitation(request, person)
            log(request, person, CHANGE, "invitation resent")
            messages.success(request, _("Invitation sent again."))
    elif action == "unlock" and person.deletion_requested_at:
        # VER-12: the deletion goes on at the next housekeeping run; until then nobody may sign in
        messages.error(request, _("This account is being deleted and cannot be unlocked."))
    elif action in ("lock", "unlock"):
        person.is_active = action == "unlock"
        person.save(update_fields=["is_active"])
        if action == "lock":
            end_sessions(person)
        log(request, person, CHANGE, "locked" if action == "lock" else "unlocked")
        messages.success(
            request,
            _("The account has been locked; its sessions have ended.")
            if action == "lock"
            else _("The account has been unlocked."),
        )
    elif action == "end_sessions":
        ended = end_sessions(person, keep_request=request if person.pk == request.user.pk else None)
        log(request, person, CHANGE, "sessions ended")
        messages.success(request, _("%(count)d session(s) signed out.") % {"count": ended})
    elif action == "remove_second_factor":
        removed, _details = Authenticator.objects.filter(user=person).delete()
        end_sessions(person)
        log(request, person, CHANGE, "second factor removed after identity check")
        messages.success(
            request,
            _(
                "Second factor and recovery codes removed; the person must set up a new one at the next sign-in if MFA is required."
            ),
        )
    elif action == "send_password_reset":
        # The administration never sees or sets a password: the person gets allauth's link to their address
        # and chooses one themselves. Their sessions end, in case someone else is signed in (ADR-0147).
        if not person.is_active or person.deletion_requested_at:
            messages.error(request, _("This account is locked. Unlock it first."))
            return redirect("administration:user", pk)
        from allauth.account.forms import ResetPasswordForm

        form = ResetPasswordForm(data={"email": person.email})
        if form.is_valid():
            form.save(request)
        end_sessions(person)
        log(request, person, CHANGE, "password reset link sent after identity check")
        messages.success(
            request,
            _(
                "A link to set a new password has been sent to %(email)s; it is valid for a few days. All sessions of the account have ended."
            )
            % {"email": person.email},
        )
    elif action == "finish_deletion":
        if not person.deletion_requested_at:
            raise PermissionDenied
        email = person.email
        log(request, person, DELETION, "deletion finished")
        finish_deletion(person)
        messages.success(request, _("The deletion of %(email)s has been finished.") % {"email": email})
        return redirect("administration:users")
    elif action == "delete":
        email = person.email
        log(request, person, DELETION, "deleted")
        delete_account(person)
        messages.success(request, _("The account %(email)s and all its data have been deleted.") % {"email": email})
        return redirect("administration:users")
    return redirect("administration:user", pk)


# --- Security settings ----------------------------------------------------------------------


class SecurityPolicyForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("label_suffix", "")
        super().__init__(*args, **kwargs)
        self.fields["trusted_device_days"].required = False  # left out (an older form): it stays as it is

    def clean_trusted_device_days(self):
        found = self.cleaned_data.get("trusted_device_days")
        return self.instance.trusted_device_days if found is None else found

    class Meta:
        model = SecurityPolicy
        fields = [
            "require_mfa_for_all",
            "check_breached_passwords",
            "session_idle_minutes",
            "session_max_hours",
            "trusted_device_days",
        ]


@administration("accounts.view_securitypolicy")
@reauthentication_required(allow_get=True)  # looking needs no fresh password, saving does (ADR-0152, VUI-10)
def security(request):
    policy, _created = SecurityPolicy.objects.get_or_create(pk=1)
    can_change = request.user.has_perm("accounts.change_securitypolicy")
    form = SecurityPolicyForm(request.POST or None, instance=policy)
    if not can_change:
        for field in form.fields.values():
            field.disabled = True
        if request.method == "POST":
            raise PermissionDenied
    if request.method == "POST" and form.is_valid():
        if form.has_changed():
            form.save()
            LogEntry.objects.log_actions(
                request.user.pk,
                SecurityPolicy.objects.filter(pk=1),
                CHANGE,
                change_message=[{"changed": {"fields": form.changed_data}}],
                single_object=True,
            )
            audit.record(request, "settings_changed", detail=", ".join(form.changed_data))
            messages.success(request, _("The security settings have been saved."))
        return redirect("administration:security")
    return render(request, "administration/security.html", {"form": form, "can_change": can_change})


# --- Roles (ADR-0014, ADR-0150) -------------------------------------------------------------------------
# Managing roles and assigning them is reserved for owners (all permissions,
# ``is_superuser``): whoever may hand out rights could otherwise give them to
# themselves. Predefined roles belong to the release: shown, copied, never changed here.

DORMANT_DAYS = 90


def full_permissions_only(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_superuser:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapper


class RoleForm(forms.Form):
    name = forms.CharField(label=gettext_lazy("Name"), max_length=150)
    description = forms.CharField(label=gettext_lazy("Description"), max_length=300, required=False)
    permissions = forms.MultipleChoiceField(
        label=gettext_lazy("Rights"),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        choices=[(code, label) for code, label in ADMIN_PERMISSIONS],
    )

    def __init__(self, *args, group=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.group = group

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        others = Group.objects.filter(name__iexact=name)
        if self.group is not None:
            others = others.exclude(pk=self.group.pk)
        if others.exists():
            raise forms.ValidationError(_("A role with this name already exists."))
        return name


def _role_codes(group) -> list[str]:
    return sorted(f"{p.content_type.app_label}.{p.codename}" for p in group.permissions.select_related("content_type"))


def _by_area(codes) -> list[tuple]:
    """(area name, [(code, label, why it is sensitive or "", given)]) for every area, in display order."""
    given = set(codes)
    return [
        (name, [(code, label, SENSITIVE.get(code, ""), code in given) for code, label in rights])
        for _key, name, rights in AREAS
    ]


def _ordered_roles(queryset):
    order = {key: n for n, key in enumerate(PREDEFINED_ROLES)}
    return sorted(queryset, key=lambda r: (r.key is None, order.get(r.key, 0), r.group.name.casefold()))


@administration()
@full_permissions_only
def role_list(request):
    roles = _ordered_roles(AdminRole.objects.select_related("group").annotate(members=Count("group__user")))
    rows = []
    for r in roles:
        codes = set(_role_codes(r.group))
        areas = [(name, [label for _c, label, _why, given in rights if given]) for name, rights in _by_area(codes)]
        rows.append({"role": r, "areas": [(name, labels) for name, labels in areas if labels]})
    admins = User.objects.filter(account_type=ADMIN, is_active=True)
    cutoff = timezone.now() - timedelta(days=DORMANT_DAYS)
    dormant = admins.filter(Q(last_login__lt=cutoff) | Q(last_login__isnull=True, date_joined__lt=cutoff)).order_by(
        "email"
    )
    return render(
        request,
        "administration/roles.html",
        {
            "rows": rows,
            "owners": admins.filter(is_superuser=True).order_by("email"),
            "dormant": dormant,
            "dormant_days": DORMANT_DAYS,
        },
    )


@administration()
@full_permissions_only
@reauthentication_required(allow_get=True)  # looking at a role needs no fresh password, saving does (AP6)
def role_edit(request, pk=None):
    role = get_object_or_404(AdminRole.objects.select_related("group"), pk=pk) if pk else None
    if role is not None and role.predefined:
        # Belongs to the release (ADR-0150): every update would undo a change. Shown, and copied on request.
        if request.method == "POST":
            messages.error(request, _("Predefined roles cannot be changed. Copy one to make a role of your own."))
            return redirect("administration:role_edit", role.pk)
        return render(
            request,
            "administration/role_edit.html",
            {"role": role, "readonly": True, "areas": _by_area(_role_codes(role.group))},
        )
    initial = None
    if role is not None:
        initial = {
            "name": role.group.name,
            "description": role.description,
            "permissions": [c for c in _role_codes(role.group) if c in ADMIN_PERMISSION_CODES],
        }
    elif request.GET.get("copy", "").isdigit():
        source = get_object_or_404(AdminRole.objects.select_related("group"), pk=int(request.GET["copy"]))
        initial = {
            "name": _("Copy of %(name)s") % {"name": source.group.name},
            "description": _(source.description) if source.predefined else source.description,
            "permissions": [c for c in _role_codes(source.group) if c in ADMIN_PERMISSION_CODES],
        }
    form = RoleForm(request.POST or None, initial=initial, group=role.group if role else None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic(using="default"):
            if role is None:
                group = Group.objects.create(name=form.cleaned_data["name"])
                role = AdminRole.objects.create(group=group, description=form.cleaned_data["description"])
                flag = ADDITION
            else:
                role.group.name = form.cleaned_data["name"]
                role.group.save(update_fields=["name"])
                role.description = form.cleaned_data["description"]
                role.save(update_fields=["description"])
                flag = CHANGE
            role.group.permissions.set(permission_objects(form.cleaned_data["permissions"]))
        LogEntry.objects.log_actions(
            request.user.pk,
            AdminRole.objects.filter(pk=role.pk),
            flag,
            change_message=", ".join(sorted(form.cleaned_data["permissions"])),
            single_object=True,
        )
        audit.record(request, "roles_changed", detail=f"role {role.group.name}")
        messages.success(request, _("The role has been saved."))
        return redirect("administration:roles")
    chosen = form.data.getlist("permissions") if form.is_bound else (initial or {}).get("permissions", [])
    return render(
        request,
        "administration/role_edit.html",
        {"form": form, "role": role, "readonly": False, "areas": _by_area(chosen)},
    )


@administration()
@full_permissions_only
@require_POST
@reauthentication_required
def role_delete(request, pk):
    role = get_object_or_404(AdminRole.objects.select_related("group"), pk=pk)
    if role.predefined:
        messages.error(request, _("Predefined roles cannot be deleted."))
        return redirect("administration:roles")
    name = role.group.name
    LogEntry.objects.log_actions(
        request.user.pk, AdminRole.objects.filter(pk=role.pk), DELETION, change_message="deleted", single_object=True
    )
    role.group.delete()  # takes the role and the memberships with it
    audit.record(request, "roles_changed", detail=f"role {name} deleted")
    messages.success(request, _("The role has been deleted."))
    return redirect("administration:roles")


@administration()
@full_permissions_only
@require_POST
@reauthentication_required
def user_roles(request, pk):
    person = get_object_or_404(User, pk=pk)
    if person.account_type != ADMIN:  # the database refuses it as well (ADR-0142)
        messages.error(request, _("Roles are only for administration accounts."))
        return redirect("administration:user", pk)
    chosen = set(request.POST.getlist("roles"))
    groups = [r.group for r in AdminRole.objects.select_related("group") if str(r.pk) in chosen]
    full = request.POST.get("all_permissions") == "yes"
    if person.pk == request.user.pk and not full:
        messages.error(request, _("You cannot stop being an owner yourself; another owner can do that."))
        return redirect("administration:user", pk)
    # ADR-0151: a role can be given until a day; after it, housekeeping takes it away (accounts.system).
    until = {}
    for group in groups:
        raw = request.POST.get(f"until_{group.pk}", "").strip()
        if not raw:
            continue
        try:
            day = date.fromisoformat(raw)
        except ValueError:
            day = None
        if day is None or day < timezone.localdate():
            messages.error(request, _("“%(role)s”: the last day has to be today or later.") % {"role": group.name})
            return redirect("administration:user", pk)
        until[group.pk] = day
    before = sorted(g.name for g in person.groups.all()), person.is_superuser
    before_until = dict(RoleExpiry.objects.filter(user=person).values_list("group_id", "until"))
    with transaction.atomic():
        person.groups.set(groups)
        RoleExpiry.objects.filter(user=person).exclude(group_id__in=list(until)).delete()
        for group_id, day in until.items():
            RoleExpiry.objects.update_or_create(user=person, group_id=group_id, defaults={"until": day})
    if before_until != until:
        names = {g.pk: g.name for g in groups}
        text = ", ".join(f"{names[g]} until {d.isoformat()}" for g, d in sorted(until.items())) or "none"
        LogEntry.objects.log_actions(
            request.user.pk,
            User.objects.filter(pk=person.pk),
            CHANGE,
            change_message=f"roles until: {text}",
            single_object=True,
        )
    if person.is_superuser != full:
        person.is_superuser = full
        person.save(update_fields=["is_superuser"])
    after = sorted(g.name for g in groups), full
    if before != after:
        detail = ", ".join(after[0]) + (" + all permissions" if full else "")
        LogEntry.objects.log_actions(
            request.user.pk,
            User.objects.filter(pk=person.pk),
            CHANGE,
            change_message=f"roles: {detail or 'none'}",
            single_object=True,
        )
        audit.record(request, "roles_changed", person, actor=request.user, detail=detail or "none")
        end_sessions(person, keep_request=request if person.pk == request.user.pk else None)
    messages.success(request, _("The roles have been saved."))
    return redirect("administration:user", pk)


# --- Catalogue of quantities (ADR-0015) ------------------------------------------------------------


class ConceptForm(forms.Form):
    code = forms.RegexField(
        label=gettext_lazy("Code"),
        max_length=64,
        regex=r"^(kindly|loinc|snomed):[A-Za-z0-9._-]+$",
        help_text=gettext_lazy('"loinc:<number>" for a LOINC code, otherwise "kindly:<name>".'),
    )
    name_de = forms.CharField(label=gettext_lazy("Name (German)"), max_length=120)
    name_en = forms.CharField(label=gettext_lazy("Name (English)"), max_length=120)
    unit = forms.CharField(label=gettext_lazy("Unit (UCUM)"), max_length=30, required=False)
    decimals = forms.IntegerField(label=gettext_lazy("Decimals"), min_value=0, max_value=4, initial=1)
    plausible_min = forms.FloatField(label=gettext_lazy("Plausible from"), required=False)
    plausible_max = forms.FloatField(label=gettext_lazy("Plausible to"), required=False)
    domains = forms.MultipleChoiceField(label=gettext_lazy("Areas (for sharing)"), widget=forms.CheckboxSelectMultiple)
    lab_entry = forms.BooleanField(label=gettext_lazy("Offer for entering laboratory values"), required=False)

    def __init__(self, *args, concept=None, **kwargs):
        from health.domains import DOMAINS

        super().__init__(*args, **kwargs)
        self.concept = concept
        self.fields["domains"].choices = list(DOMAINS.items())
        if concept is not None:
            self.fields["code"].disabled = True

    def clean_code(self):
        from health.models import Concept

        code = self.cleaned_data["code"]
        if self.concept is None and Concept.objects.filter(code=code).exists():
            raise forms.ValidationError(_("This code is already in the catalogue."))
        return code

    def clean(self):
        data = super().clean()
        low, high = data.get("plausible_min"), data.get("plausible_max")
        if low is not None and high is not None and low > high:
            self.add_error("plausible_max", _("The upper end of the range must not be below the lower end."))
        return data


@administration("health.view_concept")
def catalog(request):
    from health.domains import DOMAINS
    from health.models import Concept

    # search by name and code, a tab per area, 50 a page (ADR-0152, AP4: it was one page of 18,000 px)
    query, area, kind = request.GET.get("q", "").strip(), request.GET.get("area", ""), request.GET.get("kind", "")
    every = Concept.objects.all()
    concepts = every.order_by("-managed", "name_de")
    if query:
        concepts = concepts.filter(Q(name_de__icontains=query) | Q(name_en__icontains=query) | Q(code__icontains=query))
    if area in DOMAINS:
        concepts = concepts.filter(domains__contains=[area])
    if kind in ("shipped", "own"):
        concepts = concepts.filter(managed=kind == "shipped")
    else:
        kind = ""
    listed = paginate(request, concepts)
    rows = [{"concept": c, "domains": [DOMAINS.get(d, d) for d in c.domains]} for c in listed["page_obj"].object_list]
    return render(
        request,
        "administration/catalog.html",
        {
            "rows": rows,
            **listed,
            "query": query,
            "area": area,
            "kind": kind,
            "areas": [(key, name) for key, name in DOMAINS.items() if every.filter(domains__contains=[key]).exists()],
            "tabs": tabs(
                request,
                "kind",
                [
                    ("", _("all"), every.count()),
                    ("shipped", _("shipped"), every.filter(managed=True).count()),
                    ("own", _("own"), every.filter(managed=False).count()),
                ],
                kind,
            ),
        },
    )


@administration("health.change_concept")
def catalog_edit(request, code=None):
    from health.models import Concept

    concept = get_object_or_404(Concept, code=code) if code else None
    if concept is not None and concept.managed:
        raise PermissionDenied  # shipped with kindly, kept up to date by every migrate
    initial = None
    if concept is not None:
        initial = {
            f: getattr(concept, f)
            for f in ("code", "name_de", "name_en", "unit", "decimals", "plausible_min", "plausible_max", "domains")
        }
        initial["lab_entry"] = concept.entry_group == "lab"
    form = ConceptForm(request.POST or None, initial=initial, concept=concept)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        values = {
            f: data[f] for f in ("name_de", "name_en", "unit", "decimals", "plausible_min", "plausible_max", "domains")
        }
        values["entry_group"] = "lab" if data["lab_entry"] else ""
        if concept is None:
            concept = Concept.objects.create(code=data["code"], managed=False, **values)
            flag = ADDITION
        else:
            Concept.objects.filter(pk=concept.pk).update(**values)
            flag = CHANGE
        # Change history only: the catalogue holds no personal data and is not a security matter.
        LogEntry.objects.log_actions(
            request.user.pk,
            Concept.objects.filter(pk=concept.pk),
            flag,
            change_message="catalogue entry saved",
            single_object=True,
        )
        messages.success(request, _("The catalogue entry has been saved."))
        return redirect("administration:catalog")
    return render(request, "administration/catalog_edit.html", {"form": form, "concept": concept})


# --- Schedule (ADR-0027) -----------------------------------------------------------------------------


def fetched_sources() -> list:
    """The sources kindly fetches by itself (file uploads have no interval)."""
    from sources import registry
    from sources.sync import choose_strategy

    return [a for a in registry.all_adapters() if any(choose_strategy(t.capabilities) for t in a.data_types.values())]


class ScheduleForm(forms.Form):
    sync_minutes = forms.IntegerField(
        label=gettext_lazy("Fetch data every … minutes"),
        min_value=15,
        max_value=1440,
        help_text=gettext_lazy("For all services without their own interval: 15 to 1440 minutes (once a day)."),
    )
    analysis_hour = forms.TypedChoiceField(
        label=gettext_lazy("Daily analyses at"),
        coerce=int,
        choices=[(h, f"{h:02d}:00") for h in range(24)],
        help_text=gettext_lazy(
            "Every night at this hour %(brand)s brings the analyses of all persons up to date; after "
            "new data also during the day, at most every three hours. Best after the night's "
            "sleep data has usually arrived."
        ),
    )


def retention() -> list:
    """Of the personal accounts at least N weeks old, how many were still signed in after N weeks (only sums)."""
    people = User.objects.filter(is_staff=False, is_superuser=False).exclude(account_type="professional")
    now = timezone.now()
    found = []
    for n in (4, 8):
        old = people.filter(date_joined__lte=now - timedelta(weeks=n))
        still = sum(
            1
            for joined, last in old.values_list("date_joined", "last_login")
            if last and last >= joined + timedelta(weeks=n)
        )
        found.append({"weeks": n, "active": still, "of": old.count()})
    return found


@administration("core.view_usagecount")
def usage(request):
    """How many accounts use what (Zielgruppen Z0.2, ADR-0122): sums per week, never a person."""
    from core.modules import MODULES, PACKAGES
    from core.usage import summary

    found = summary()
    found["retention"] = retention()
    names = {**{k: m.name for k, m in MODULES.items()}}
    for row in found["features"]:
        row["name"] = names.get(row["key"], row["key"])
    for row in found["topics"]:
        row["name"] = PACKAGES[row["key"]].name if row["key"] in PACKAGES else row["key"]
    return render(request, "administration/usage.html", found)


@administration("sources.view_schedule")
@reauthentication_required(allow_get=True)
def schedule(request):
    """The schedule (ADR-0027) as two small forms (ADR-0152, AP4.7): the interval for all services and the hour of
    the analyses; with ?source=<key> the own interval of one service. The table of the data sources shows them."""
    from django.conf import settings

    from sources.models import Schedule

    current = Schedule.objects.filter(pk=1).first()
    can_change = request.user.has_perm("sources.change_schedule")
    if request.method == "POST" and not can_change:
        raise PermissionDenied
    only = request.GET.get("source", "")
    adapter = next((a for a in fetched_sources() if a.source == only), None) if only else None
    if only and adapter is None:
        raise Http404
    own = dict(current.source_minutes or {}) if current else {}
    if adapter is not None:
        form = IntervalForm(request.POST or None, initial={"minutes": own.get(only)}, label=adapter.label)
    else:
        form = ScheduleForm(
            request.POST or None,
            initial={
                "sync_minutes": current.sync_minutes if current else settings.KINDLY_SYNC_INTERVAL_MINUTES,
                "analysis_hour": current.analysis_hour if current else 5,
            },
        )
    if not can_change:
        for field in form.fields.values():
            field.disabled = True
    if request.method == "POST" and form.is_valid():
        if form.has_changed():
            if adapter is not None:
                if form.cleaned_data["minutes"]:
                    own[only] = form.cleaned_data["minutes"]
                else:
                    own.pop(only, None)
                values = {"source_minutes": own}
            else:
                values = {
                    "sync_minutes": form.cleaned_data["sync_minutes"],
                    "analysis_hour": form.cleaned_data["analysis_hour"],
                }
            Schedule.objects.update_or_create(pk=1, defaults=values)
            # Change history only: the schedule holds no personal data and is not a security matter.
            changed = [f"source_{only}"] if adapter is not None else form.changed_data
            LogEntry.objects.log_actions(
                request.user.pk,
                Schedule.objects.filter(pk=1),
                CHANGE,
                change_message=[{"changed": {"fields": changed}}],
                single_object=True,
            )
            messages.success(request, _("The schedule has been saved. It applies from each service's next fetch."))
        return redirect("administration:sources")
    return render(request, "administration/schedule.html", {"form": form, "can_change": can_change, "adapter": adapter})


class IntervalForm(forms.Form):
    minutes = forms.IntegerField(
        label=gettext_lazy("Fetch every … minutes"),
        min_value=15,
        max_value=1440,
        required=False,
        help_text=gettext_lazy("Empty: as for all services."),
    )

    def __init__(self, *args, label="", **kwargs):
        super().__init__(*args, **kwargs)


# --- Professional accounts (ADR-0035) -------------------------------------------------------


@administration("accounts.review_professional")
def professionals(request):
    """Professional accounts waiting for approval, and the latest decided ones.
    Only what the account says about itself and why it is checked: never
    whose data it is about."""
    waiting = User.objects.filter(account_type="professional", review="pending").order_by("date_joined")
    decided = User.objects.filter(account_type="professional").exclude(review="pending").order_by("-date_joined")[:30]
    return render(request, "administration/professionals.html", {"waiting": waiting, "decided": decided})


@administration("accounts.review_professional")
@require_POST
@reauthentication_required  # an approval opens shared health data (ADR-0141, E4)
def professional_decide(request, pk):
    person = get_object_or_404(User, pk=pk, account_type="professional")
    decision = request.POST.get("decision")
    back = (
        redirect("administration:user", pk)
        if request.POST.get("back") == "user"
        else redirect("administration:professionals")
    )
    if decision == "withdraw":
        return _withdraw_approval(request, person, back)
    if decision not in ("approved", "rejected"):
        raise PermissionDenied
    person.review = decision
    person.save(update_fields=["review"])
    event = "professional_approved" if decision == "approved" else "professional_rejected"
    audit.record(request, event, person, actor=request.user, detail=person.review_note)
    LogEntry.objects.log_actions(
        request.user.pk,
        User.objects.filter(pk=person.pk),
        CHANGE,
        change_message=f"professional account {decision}",
        single_object=True,
    )
    if decision == "approved":
        from allauth.account.adapter import get_adapter
        from allauth.core.context import request_context

        with request_context(request):
            get_adapter().send_mail(
                "accounts/email/professional_approved",
                person.email,
                {"user": person, "url": request.build_absolute_uri(reverse("home"))},
            )
    messages.success(request, _("Saved."))
    return back


def _withdraw_approval(request, person, back):
    """An approval given by mistake is taken back (ADR-0141, E5): the account stays and can sign in, but sees
    no shared data any more, at once (sharing.care checks the approval on every request); its sessions end."""
    if not person.professional_approved:
        messages.error(request, _("This professional account is not approved."))
        return back
    if request.POST.get("confirm") != "yes":
        messages.error(request, _("Please confirm the action first."))
        return back
    person.review = "rejected"
    person.save(update_fields=["review"])
    end_sessions(person)
    audit.record(request, "professional_rejected", person, actor=request.user, detail="approval withdrawn")
    LogEntry.objects.log_actions(
        request.user.pk,
        User.objects.filter(pk=person.pk),
        CHANGE,
        change_message="professional approval withdrawn",
        single_object=True,
    )
    messages.success(
        request,
        _("The approval has been withdrawn: the account sees no shared data any more, and its sessions have ended."),
    )
    return back


@administration("assistant.view_knowledge")
def knowledge(request):
    """The assistant's shared research knowledge (ADR-0087, ADR-0101): nothing about any person.
    Checked statements wait until research with a second API key finds their publication again, or
    until an administrator approves them; any can be taken out."""
    from assistant.knowledge import usable
    from assistant.models import Knowledge

    if request.method == "POST":
        if not request.user.has_perm("assistant.change_knowledge"):
            raise PermissionDenied
        item = get_object_or_404(Knowledge, uid=request.POST.get("uid"))
        if request.POST.get("action") == "approve":
            Knowledge.objects.filter(pk=item.pk).update(approved=True, approved_at=timezone.now())
            history(request, item, CHANGE, "knowledge approved")  # ADR-0141, E4
            messages.success(request, _("Approved. The assistant may use it now."))
        else:
            Knowledge.objects.filter(pk=item.pk).update(status=Knowledge.REMOVED)
            history(request, item, CHANGE, "knowledge taken out")
            messages.success(request, _("Taken out. The assistant no longer uses it, and it is not added again."))
        return redirect(f"{reverse('administration:knowledge')}?show={request.POST.get('show', 'valid')}")
    show = request.GET.get("show", "valid")
    if show == "removed":
        items = Knowledge.objects.filter(status=Knowledge.REMOVED)
    elif show == "waiting":
        items = Knowledge.objects.filter(status=Knowledge.VALID, sightings__lt=2, approved=False).exclude(registry="")
    else:
        show, items = "valid", usable()
    query = (request.GET.get("q") or "").strip()
    if query:
        items = items.filter(Q(claim__icontains=query) | Q(topic__icontains=query) | Q(title__icontains=query))
    waiting = (
        Knowledge.objects.filter(status=Knowledge.VALID, sightings__lt=2, approved=False).exclude(registry="").count()
    )
    count = usable().count()
    listed = paginate(request, items.order_by("-created_at"))
    return render(
        request,
        "administration/knowledge.html",
        {
            "items": listed["page_obj"].object_list,
            **listed,
            "show": show,
            "query": query,
            "count": count,
            "waiting": waiting,
            "tabs": tabs(
                request,
                "show",
                [
                    ("valid", _("In use"), count),
                    ("waiting", _("Waiting for confirmation"), waiting),
                    ("removed", _("Taken out"), Knowledge.objects.filter(status=Knowledge.REMOVED).count()),
                ],
                show,
            ),
        },
    )

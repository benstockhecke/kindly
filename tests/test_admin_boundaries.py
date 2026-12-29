"""
The boundaries of the administration (ADR-0141, review of 2026-12-09): admin accounts and professional accounts
reach only what is listed for them, every module added later included; /admin/ only with all permissions and
without side ways; admin accounts are managed only with all permissions. All accounts are synthetic.
"""

import re

import pytest
from django.contrib.auth.models import Group
from django.test import Client
from django.urls import URLPattern, URLResolver, get_resolver, reverse

from conftest import PASSWORD, login

pytestmark = pytest.mark.django_db(databases=["default", "data"])

# Written out here on purpose, not imported from the middleware: a page joins these lists only by a decision.
ADMIN_REACHES = {
    "version",
    "favicon",
    "privacy",
    "imprint",
    "consent",
    "address_choice",
    "session_keep_alive",
    "personal_settings",
    "profile_picture",
    "security_log",
    "tour_done",  # a flag of the own account: the interactive introduction was seen (ADR-0193)
}
PROFESSIONAL_REACHES = ADMIN_REACHES | {
    "home",
    "practice",
    "export_data",
    "export_download",
    "delete_account",
    "notification_settings",
}  # ADR-0149
PROFESSIONAL_PAGES = {("home", "save"), ("home", "add")}  # arranging the start page
OWN_ACCOUNT_PREFIXES = ("account_", "mfa_", "usersessions_")


def patterns(resolver=None, prefix="", namespace=""):
    """(namespace, name, path) of every URL pattern without parameters."""
    resolver = resolver or get_resolver()
    for p in resolver.url_patterns:
        if isinstance(p, URLResolver):
            ns = ":".join(filter(None, [namespace, p.namespace]))
            yield from patterns(p, prefix + str(p.pattern), ns)
        elif isinstance(p, URLPattern):
            route = prefix + str(p.pattern)
            if "<" in route or "(?P" in route:
                continue
            yield namespace, p.name, "/" + re.sub(r"[\^$]", "", route)


def signed_in(make_user, totp_for, email, *, superuser=False, roles=()):
    account = make_user(email, staff=True)
    account.is_superuser = superuser
    account.save()
    account.groups.set(Group.objects.filter(name__in=roles))
    code, _ = totp_for(account)
    client = Client()
    login(client, email)
    client.post(reverse("mfa_authenticate"), {"code": code()})
    client.post(reverse("account_reauthenticate"), {"password": PASSWORD})
    client.account = account
    return client


def professional(make_user, email="doc@example.com", review="approved"):
    doc = make_user(email, kind="professional")
    doc.profession, doc.first_name, doc.review = "doctor", "Dr. Synthetic", review
    doc.save()
    client = Client()
    login(client, email)
    return client


def own_account(name):
    return name in ADMIN_REACHES or (name or "").startswith(OWN_ACCOUNT_PREFIXES)


def test_admin_accounts_reach_only_the_administration_and_their_own_account(make_user, totp_for):
    admin = signed_in(make_user, totp_for, "admin@example.com", superuser=True)
    checked, missing = 0, []
    for namespace, name, path in patterns():
        if namespace.split(":")[0] in ("administration", "admin"):
            continue
        if not namespace and own_account(name):
            continue
        if name in ("account_logout",):
            continue
        response = admin.get(path)
        checked += 1
        if not (response.status_code == 302 and response.url == reverse("administration:index")):
            missing.append(f"{namespace}:{name} {path} -> {response.status_code}")
    assert checked > 100 and missing == []


def test_professionals_reach_only_whom_they_accompany_and_their_own_account(make_user):
    doc = professional(make_user)
    checked, missing = 0, []
    for namespace, name, path in patterns():
        if namespace.split(":")[0] in ("care", "guest", "feedback", "notices", "administration", "admin"):
            continue
        if (
            not namespace
            and (name in PROFESSIONAL_REACHES or own_account(name))
            or (namespace, name) in PROFESSIONAL_PAGES
        ):
            continue
        response = doc.get(path)
        checked += 1
        if not (response.status_code == 302 and response.url == reverse("home")):
            missing.append(f"{namespace}:{name} {path} -> {response.status_code}")
    assert checked > 100 and missing == []


@pytest.mark.parametrize(
    "path",
    [
        "/medications/",
        "/reminders/",
        "/questionnaires/",
        "/plan/",
        "/goals/",
        "/headache/",
        "/focus/",
        "/energy/",
        "/shifts/",
        "/settings/modules/",
        "/enter/",
        "/topics/",
        "/people/",
    ],
)
def test_the_areas_found_open_lead_back_to_the_administration(make_user, totp_for, path):
    admin = signed_in(make_user, totp_for, "admin@example.com", superuser=True)
    response = admin.get(path)
    assert response.status_code == 302 and response.url == reverse("administration:index")


@pytest.mark.parametrize("path", ["/headache/", "/focus/", "/energy/", "/shifts/"])
def test_professionals_do_not_reach_the_topic_modules(make_user, path):
    response = professional(make_user).get(path)
    assert response.status_code == 302 and response.url == reverse("home")


def test_an_admin_account_creates_no_health_data_and_sees_none_it_had(make_user, totp_for):
    from core.rls import subject_context
    from meds.models import Medication

    alice = make_user("alice@example.com")
    person = Client()
    login(person, "alice@example.com")
    person.post(reverse("meds:index"), {"action": "add", "name": "Synthetic-Med", "time": "08:00"})
    with subject_context(alice.subject_id):
        assert Medication.objects.filter(subject_id=alice.subject_id).count() == 1

    admin = signed_in(make_user, totp_for, "admin@example.com", superuser=True)
    response = admin.post(reverse("meds:index"), {"action": "add", "name": "Synthetic-Med-Admin", "time": "08:00"})
    assert response.status_code == 302 and response.url == reverse("administration:index")
    with subject_context(admin.account.subject_id):
        assert Medication.objects.filter(subject_id=admin.account.subject_id).count() == 0

    # a person's account never becomes an administration account (ADR-0142, test_account_kinds.py)


def test_admin_accounts_keep_their_profile_without_health_fields(make_user, totp_for):
    admin = signed_in(make_user, totp_for, "admin@example.com", superuser=True)
    form = admin.get(reverse("personal_settings")).context["form"]
    assert not {"height", "birth_year", "body_formula", "womens_health", "official_name"} & set(form.fields)


def test_the_data_under_admin_accounts_is_counted_never_shown(make_user):
    from io import StringIO

    from django.core.management import call_command

    from core.rls import ensure_subject, subject_context
    from meds import service as S

    admin = make_user("admin@example.com", staff=True)
    make_user("alice@example.com")
    with subject_context(admin.subject_id):
        ensure_subject(admin.subject_id)
        S.save(
            admin.subject_id,
            None,
            {
                "name": "Synthetic-Med-Admin",
                "active": "",
                "strength": "",
                "dose": "",
                "reason": "",
                "note": "",
                "form": "other",
                "times": ["08:00"],
                "as_needed": False,
                "start": None,
                "end": None,
                "by_email": False,
            },
        )
    out = StringIO()
    call_command("count_admin_data", stdout=out)
    text = out.getvalue()
    assert "admin accounts: 1" in text and "meds.medication: 1" in text and "Synthetic" not in text


# --- AP 2: /admin/ only with all permissions, without side ways (VER-03, VER-06) ---------------


def test_djangos_admin_is_closed_to_every_role(make_user, totp_for):
    from allauth.usersessions.models import UserSession

    full = signed_in(make_user, totp_for, "su@example.com", superuser=True)
    full.get(reverse("administration:index"))
    sessions_before = UserSession.objects.filter(user=full.account).count()
    for n, role in enumerate(("Prüfung", "Support", "Sicherheit", "Verwaltung")):
        reader = signed_in(make_user, totp_for, f"role{n}@example.com", roles=[role])
        assert reader.get("/admin/").status_code == 403, role
        assert reader.get("/admin/login/").status_code == 403, role  # never Django's password-only form
        response = reader.post(
            reverse("admin:accounts_user_changelist"), {"action": "end_sessions", "_selected_action": [full.account.pk]}
        )
        assert response.status_code == 403, role
        response = reader.post(
            reverse("admin:accounts_securitypolicy_change", args=[1]),
            {"check_breached_passwords": "", "session_idle_minutes": "60", "session_max_hours": "24"},
        )
        assert response.status_code == 403, role
    assert UserSession.objects.filter(user=full.account).count() == sessions_before


def test_all_permissions_see_djangos_admin_but_change_no_rights_lock_or_security_there(make_user, totp_for):
    from accounts.models import SecurityPolicy

    full = signed_in(make_user, totp_for, "su@example.com", superuser=True)
    alice = make_user("alice@example.com")
    assert full.get("/admin/").status_code == 200
    page = full.get(reverse("admin:accounts_user_changelist")).content.decode()
    assert "end_sessions" not in page and "resend_invitation" not in page and "delete_selected" not in page
    full.post(
        reverse("admin:accounts_user_change", args=[alice.pk]),
        {"email": alice.email, "language": "de", "is_active": "", "is_staff": "on", "is_superuser": "on"},
    )
    alice.refresh_from_db()
    assert alice.is_active and not alice.is_staff and not alice.is_superuser
    assert full.get(reverse("admin:accounts_user_delete", args=[alice.pk])).status_code == 403
    policy = SecurityPolicy.objects.get_or_create(pk=1)[0]
    breached = policy.check_breached_passwords
    full.post(
        reverse("admin:accounts_securitypolicy_change", args=[1]),
        {"check_breached_passwords": "" if breached else "on", "session_idle_minutes": "60", "session_max_hours": "24"},
    )
    policy.refresh_from_db()
    assert policy.check_breached_passwords == breached and policy.session_idle_minutes != 60


# --- AP 3: admin accounts are managed only with all permissions (VER-04, VER-05) ---------------


def test_support_cannot_take_over_an_invited_admin_account(make_user, totp_for):
    full = signed_in(make_user, totp_for, "su@example.com", superuser=True)
    support = signed_in(make_user, totp_for, "support@example.com", roles=["Support"])
    invited = make_user("invadmin@example.com", staff=True, password=None)
    invited.groups.set(Group.objects.filter(name="Verwaltung"))
    assert support.post(reverse("administration:user_invitation_link", args=[invited.pk])).status_code == 403
    assert act(support, invited, "resend_invitation").status_code == 403
    assert full.post(reverse("administration:user_invitation_link", args=[invited.pk])).status_code == 200


def act(client, person, action, confirm=False):
    return client.post(
        reverse("administration:user_action", args=[person.pk, action]), {"confirm": "yes"} if confirm else {}
    )


def test_support_cannot_lock_or_weaken_other_admin_accounts(make_user, totp_for):
    from allauth.mfa.models import Authenticator

    support = signed_in(make_user, totp_for, "support@example.com", roles=["Support"])
    full_role = make_user("full@example.com", staff=True)
    full_role.groups.set(Group.objects.filter(name="Verwaltung"))
    security = make_user("security@example.com", staff=True)
    security.groups.set(Group.objects.filter(name="Sicherheit"))
    totp_for(security)
    assert act(support, full_role, "lock").status_code == 403
    assert act(support, full_role, "end_sessions").status_code == 403
    assert act(support, security, "remove_second_factor", confirm=True).status_code == 403
    full_role.refresh_from_db()
    assert full_role.is_active and Authenticator.objects.filter(user=security).exists()
    # people and professionals: as before
    alice = make_user("alice@example.com")
    assert act(support, alice, "lock").status_code == 302
    alice.refresh_from_db()
    assert not alice.is_active
    # their own other sessions: still possible
    assert act(support, support.account, "end_sessions").status_code == 302


# --- AP 4: the same rules for every action (VER-07, VER-08) -------------------------------------


def age_sign_in(client):
    """The last password entry is older than five minutes."""
    import time

    session = client.session
    for key in list(session.keys()):
        if "authentication_records" in key or key == "account_authentication_methods":
            session[key] = [{**r, "at": time.time() - 600} for r in session[key]]
    session.save()


def test_approving_a_professional_needs_a_fresh_sign_in(make_user, totp_for):
    full = signed_in(make_user, totp_for, "su@example.com", superuser=True)
    professional(make_user, review="pending")
    from django.contrib.auth import get_user_model

    doc = get_user_model().objects.get(email="doc@example.com")
    age_sign_in(full)
    response = full.post(reverse("administration:professional_decide", args=[doc.pk]), {"decision": "approved"})
    assert response.status_code == 302 and response.url.startswith(reverse("account_reauthenticate"))
    doc.refresh_from_db()
    assert doc.review == "pending"


def test_an_approval_can_be_withdrawn_and_ends_the_access_at_once(make_user, totp_for):
    from allauth.usersessions.models import UserSession
    from django.contrib.admin.models import LogEntry
    from django.contrib.auth import get_user_model

    from accounts.models import SecurityEvent
    from sharing.context import claim_shares
    from test_sharing import signed_in as person_signed_in

    make_user("alice@example.com")
    doc_client = professional(make_user)
    doc = get_user_model().objects.get(email="doc@example.com")
    person_signed_in("alice@example.com").post(
        reverse("sharing:new"),
        {
            "role": "doctor",
            "kind": "account",
            "label": "Doctor",
            "email": "doc@example.com",
            "domains": ["sleep"],
            "items": ["values"],
            "duration": "0",
            "consent": "on",
            "official_name": "Alice Example",
        },
    )
    claim_shares(doc)
    [shown] = doc_client.get(reverse("care:index")).context["shares"]
    assert doc_client.get(reverse("care:person", args=[shown.pk])).status_code == 200

    full = signed_in(make_user, totp_for, "su@example.com", superuser=True)
    page = full.get(reverse("administration:professionals")).content.decode()
    assert 'value="withdraw"' in page
    assert 'value="withdraw"' in full.get(reverse("administration:user", args=[doc.pk])).content.decode()
    decide = reverse("administration:professional_decide", args=[doc.pk])
    full.post(decide, {"decision": "withdraw"})  # not confirmed: nothing happens
    doc.refresh_from_db()
    assert doc.professional_approved
    full.post(decide, {"decision": "withdraw", "confirm": "yes", "back": "user"})
    doc.refresh_from_db()
    assert doc.review == "rejected"
    assert SecurityEvent.objects.filter(user=doc, kind="professional_rejected").exists()
    assert LogEntry.objects.filter(object_id=str(doc.pk), change_message="professional approval withdrawn").exists()
    assert not UserSession.objects.filter(user=doc).exists()
    login(doc_client, "doc@example.com")  # can still sign in, but sees nothing shared
    response = doc_client.get(reverse("care:person", args=[shown.pk]))
    assert response.status_code == 302 and response.url == reverse("care:waiting")
    from sharing import care

    assert not care._may_see(doc)


def test_approving_knowledge_is_in_the_change_history(make_user, totp_for):
    from django.contrib.admin.models import LogEntry
    from django.utils import timezone

    from assistant.models import Knowledge
    from conftest import db_role

    full = signed_in(make_user, totp_for, "su@example.com", superuser=True)
    with db_role("kindly_worker"):
        item = Knowledge.objects.create(
            source_id="pmid:1",
            claim_hash="h",
            claim="Synthetic claim",
            status="valid",
            source_kind="pmid",
            url="https://example.com/1",
            checked_at=timezone.now(),
        )
    full.post(reverse("administration:knowledge"), {"uid": item.uid, "action": "approve"})
    full.post(reverse("administration:knowledge"), {"uid": item.uid, "action": "remove"})
    messages = set(LogEntry.objects.filter(object_id=str(item.pk)).values_list("change_message", flat=True))
    assert messages == {"knowledge approved", "knowledge taken out"}


# --- AP 5: what the pages offer and count (VER-09 to VER-13) ------------------------------------


def test_the_account_page_offers_only_what_the_role_may_do(make_user, totp_for):
    alice = make_user("alice@example.com")
    invited = make_user("bob@example.com", password=None)
    reader = signed_in(make_user, totp_for, "reader@example.com", roles=["Prüfung"])
    for person in (alice, invited):
        page = reader.get(reverse("administration:user", args=[person.pk]))
        assert page.status_code == 200 and not page.context["can"]["any"]
        html = page.content.decode()
        assert "administration/users/%d/action" % person.pk not in html and "invitation-link" not in html
    support = signed_in(make_user, totp_for, "support@example.com", roles=["Support"])
    full = make_user("full@example.com", staff=True)
    full.is_superuser = True
    full.save()
    can = support.get(reverse("administration:user", args=[full.pk])).context["can"]
    assert not can["any"]  # an admin account: nothing for a role (E2)
    can = support.get(reverse("administration:user", args=[alice.pk])).context["can"]
    assert can["lock"] and can["end_sessions"] and not can["delete"]


def test_the_overview_links_failed_sign_ins_only_with_the_right_to_read_the_log(make_user, totp_for):
    from accounts.models import SecurityEvent

    alice = make_user("alice@example.com")
    SecurityEvent.objects.create(user=alice, kind="mfa_failed")
    no_role = signed_in(make_user, totp_for, "norole@example.com")  # every predefined role may read the log
    html = no_role.get(reverse("administration:index")).content.decode()
    assert "?kind=mfa_failed" not in html
    full = signed_in(make_user, totp_for, "su@example.com", superuser=True)
    html = full.get(reverse("administration:index")).content.decode()
    assert "?kind=mfa_failed" in html


def test_the_change_history_is_shown_in_german(make_user, totp_for):
    full = signed_in(make_user, totp_for, "su@example.com", superuser=True)
    alice = make_user("alice@example.com")
    act(full, alice, "lock")
    act(full, alice, "unlock")
    act(full, alice, "end_sessions")
    from django.contrib.admin.models import LogEntry

    assert set(LogEntry.objects.filter(object_id=str(alice.pk)).values_list("change_message", flat=True)) == {
        "locked",
        "unlocked",
        "sessions ended",
    }  # stored as before (E6)
    history = [text for _e, text in full.get(reverse("administration:user", args=[alice.pk])).context["history"]]
    assert history == ["Sitzungen abgemeldet", "entsperrt", "gesperrt"]


def test_the_overview_counts_match_the_lists(make_user, totp_for):
    from accounts.models import SecurityEvent

    full = signed_in(make_user, totp_for, "su@example.com", superuser=True)
    alice = make_user("alice@example.com")
    make_user("open@example.com", password=None)  # an open invitation
    locked = make_user("locked@example.com", password=None)
    locked.is_active = False
    locked.save()
    SecurityEvent.objects.create(user=alice, kind="login_failed")
    for _n in range(3):
        SecurityEvent.objects.create(user=alice, kind="mfa_failed")
    counts = full.get(reverse("administration:index")).context["counts"]
    assert counts["invited"] == 1  # as on the invitations page and under "invited"
    assert counts["invited"] == full.get(reverse("administration:users")).context["figures"]["invited"]
    assert counts["without_mfa"] == 1  # alice; not the invited ones without a password
    assert counts["failed_passwords_24h"] == 1 and counts["failed_codes_24h"] == 3


def test_an_account_being_deleted_cannot_be_unlocked_but_its_deletion_finished(make_user, totp_for):
    from django.contrib.auth import get_user_model
    from django.utils import timezone

    full = signed_in(make_user, totp_for, "su@example.com", superuser=True)
    support = signed_in(make_user, totp_for, "support@example.com", roles=["Support"])
    gone = make_user("gone@example.com")
    gone.deletion_requested_at, gone.is_active = timezone.now(), False
    gone.save()
    can = full.get(reverse("administration:user", args=[gone.pk])).context["can"]
    assert not can["unlock"] and can["finish_deletion"]
    act(support, gone, "unlock")
    gone.refresh_from_db()
    assert not gone.is_active
    assert act(support, gone, "finish_deletion", confirm=True).status_code == 403
    act(full, gone, "finish_deletion")  # not confirmed
    assert get_user_model().objects.filter(pk=gone.pk).exists()
    act(full, gone, "finish_deletion", confirm=True)
    assert not get_user_model().objects.filter(pk=gone.pk).exists()


def test_a_locked_invited_account_gets_no_invitation(make_user, totp_for):
    from django.core import mail

    full = signed_in(make_user, totp_for, "su@example.com", superuser=True)
    invited = make_user("bob@example.com", password=None)
    invited.is_active = False
    invited.save()
    page = full.get(reverse("administration:user", args=[invited.pk]))
    assert not page.context["can"]["invite"] and page.context["can"]["invite_locked"]
    sent = len(mail.outbox)
    act(full, invited, "resend_invitation")
    assert len(mail.outbox) == sent
    response = full.post(reverse("administration:user_invitation_link", args=[invited.pk]))
    assert response.status_code == 302 and response.url == reverse("administration:user", args=[invited.pk])

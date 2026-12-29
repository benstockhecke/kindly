"""
Administration roles (ADR-0014). All accounts are synthetic.
"""

import pytest
from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import Group
from django.test import Client
from django.urls import reverse

from accounts.models import AdminRole, SecurityEvent
from accounts.roles import PREDEFINED_ROLES
from conftest import PASSWORD, login

pytestmark = pytest.mark.django_db


def signed_in_admin(make_user, totp_for, email, *, roles=(), superuser=False):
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


def act(client, person, action, confirm=False):
    return client.post(
        reverse("administration:user_action", args=[person.pk, action]), {"confirm": "yes"} if confirm else {}
    )


def rights(group):
    return {f"{p.content_type.app_label}.{p.codename}" for p in group.permissions.all()}


def test_predefined_roles_exist_with_their_rights():
    from accounts.roles import ADMIN_PERMISSION_CODES

    for key, (name, description, codes) in PREDEFINED_ROLES.items():
        role = AdminRole.objects.get(key=key)
        assert role.predefined and role.group.name == name and role.description == description
        assert rights(role.group) == set(codes), name  # every code exists as a permission
        assert set(codes) <= set(ADMIN_PERMISSION_CODES), name
    assert rights(AdminRole.objects.get(key="admin").group) == set(ADMIN_PERMISSION_CODES)


def test_every_right_is_in_exactly_one_area_and_every_area_has_rights():
    from accounts.roles import ADMIN_PERMISSION_CODES, AREAS, SENSITIVE

    assert len(ADMIN_PERMISSION_CODES) == len(set(ADMIN_PERMISSION_CODES))
    assert all(rights_ for _k, _n, rights_ in AREAS)
    assert set(SENSITIVE) <= set(ADMIN_PERMISSION_CODES)


def test_an_update_brings_predefined_roles_back_in_line_and_leaves_own_roles_alone():
    """ADR-0150: before, predefined roles were filled once and then missed every right added later."""
    from accounts.roles import ensure_predefined_roles, permission_objects

    support = AdminRole.objects.get(key="support")
    support.group.permissions.set(permission_objects(["accounts.view_user"]))
    support.group.name = "Hilfe"
    support.group.save()
    support.description = "old"
    support.save()
    own = Group.objects.create(name="Eigene")
    AdminRole.objects.create(group=own, description="mine")
    own.permissions.set(permission_objects(["accounts.view_user"]))
    ensure_predefined_roles()
    support.refresh_from_db()
    support.group.refresh_from_db()
    assert support.group.name == "Support" and support.description == PREDEFINED_ROLES["support"][1]
    assert rights(support.group) == set(PREDEFINED_ROLES["support"][2])
    assert rights(own) == {"accounts.view_user"} and AdminRole.objects.get(group=own).description == "mine"


def test_an_own_role_with_the_name_of_a_predefined_one_keeps_it():
    from accounts.roles import ensure_predefined_roles

    Group.objects.filter(kindly_role__key="offer").delete()  # takes the role with it
    mine = Group.objects.create(name="Angebot")
    AdminRole.objects.create(group=mine)
    ensure_predefined_roles()
    assert AdminRole.objects.get(key="offer").group.name == "Angebot (kindly)"
    assert not AdminRole.objects.get(group=mine).predefined


def test_the_update_keeps_the_rights_of_every_account(make_user):
    """The migration (0033): a predefined role with members becomes a role of one's own with the same rights and
    members, so that nobody gets more or fewer rights through the update; one without members gets its key."""
    import importlib

    from django.apps import apps
    from django.db import connection

    from accounts.roles import permission_objects

    keep_rights = importlib.import_module("accounts.migrations.0033_role_keys").keep_rights
    old_full = Group.objects.create(name="Volle Verwaltung")
    AdminRole.objects.create(group=old_full, predefined=True, description="x")
    old_full.permissions.set(permission_objects(["accounts.view_user", "feedback.view_feedback"]))
    helper = make_user("helper@example.com", staff=True)
    helper.groups.add(old_full)
    AdminRole.objects.get(key="offer").delete()
    Group.objects.filter(name="Angebot").delete()
    unused = Group.objects.create(name="Bausteine")
    AdminRole.objects.create(group=unused, predefined=True)

    class Editor:
        pass

    editor = Editor()
    editor.connection = connection
    keep_rights(apps, editor)
    old_full.refresh_from_db()
    kept = AdminRole.objects.get(group=old_full)
    assert old_full.name == "Volle Verwaltung (bisher)" and not kept.predefined and kept.key is None
    assert set(helper.groups.values_list("name", flat=True)) == {"Volle Verwaltung (bisher)"}
    assert rights(old_full) == {"accounts.view_user", "feedback.view_feedback"}
    assert AdminRole.objects.get(group=unused).key == "offer"


def test_predefined_roles_are_shown_and_copied_not_changed(make_user, totp_for):
    boss = signed_in_admin(make_user, totp_for, "boss@example.com", superuser=True)
    support = AdminRole.objects.get(key="support")
    page = boss.get(reverse("administration:role_edit", args=[support.pk]))
    assert page.status_code == 200 and page.context["readonly"] and "form" not in page.context
    boss.post(reverse("administration:role_edit", args=[support.pk]), {"name": "Support", "permissions": []})
    assert rights(support.group) == set(PREDEFINED_ROLES["support"][2])
    copy = boss.get(reverse("administration:role_new") + f"?copy={support.pk}")
    assert copy.context["form"].initial["name"] == "Kopie von Support"
    assert set(copy.context["form"].initial["permissions"]) == set(PREDEFINED_ROLES["support"][2])
    html = copy.content.decode()
    assert 'value="accounts.lock_user" id="right-accountslock_user" checked' in html
    assert "heikel" in html  # sensitive rights are marked


def test_the_roles_page_names_the_owners_and_dormant_administration_accounts(make_user, totp_for):
    from datetime import timedelta

    from django.utils import timezone

    boss = signed_in_admin(make_user, totp_for, "boss@example.com", superuser=True)
    old = make_user("old@example.com", staff=True)
    old.last_login = timezone.now() - timedelta(days=120)
    old.save()
    recent = make_user("recent@example.com", staff=True)
    recent.last_login = timezone.now()
    recent.save()
    page = boss.get(reverse("administration:roles"))
    assert [o.email for o in page.context["owners"]] == ["boss@example.com"]
    assert [a.email for a in page.context["dormant"]] == ["old@example.com"]


def test_the_new_roles_do_what_they_say(make_user, totp_for):
    pros = signed_in_admin(make_user, totp_for, "pros@example.com", roles=["Fachkonten-Prüfung"])
    assert pros.get(reverse("administration:professionals")).status_code == 200
    assert act(pros, make_user(), "lock").status_code == 403
    ops = signed_in_admin(make_user, totp_for, "ops@example.com", roles=["Betrieb"])
    assert ops.get(reverse("administration:operations")).status_code == 200
    assert ops.get(reverse("administration:schedule")).status_code == 200
    assert ops.get(reverse("administration:users")).status_code == 403
    content = signed_in_admin(make_user, totp_for, "content@example.com", roles=["Inhalte"])
    assert content.get(reverse("administration:catalog")).status_code == 200
    assert content.get(reverse("administration:knowledge")).status_code == 200
    reports = signed_in_admin(make_user, totp_for, "reports@example.com", roles=["Rückmeldungen"])
    assert reports.get(reverse("administration:feedback")).status_code == 200
    audit = signed_in_admin(make_user, totp_for, "audit@example.com", roles=["Prüfung"])
    assert audit.get(reverse("administration:feedback")).status_code == 403  # page images can show health values
    assert audit.get(reverse("administration:audit_log")).status_code == 200
    assert audit.get(reverse("administration:usage")).status_code == 200
    security = signed_in_admin(make_user, totp_for, "security@example.com", roles=["Sicherheit"])
    assert security.get(reverse("administration:audit_log")).status_code == 200


def test_only_owners_change_the_members_of_a_group_with_medical_functions(make_user, totp_for):
    from accounts.models import PersonGroup
    from core.models import MedicalPart

    offer = signed_in_admin(make_user, totp_for, "offer@example.com", roles=["Angebot"])
    boss = signed_in_admin(make_user, totp_for, "boss@example.com", superuser=True)
    alice, bob = make_user("alice@example.com"), make_user("bob@example.com")
    trial, medical = PersonGroup.objects.create(name="Test"), PersonGroup.objects.create(name="Glukose")
    MedicalPart.objects.create(key="glucose", on=False, everyone=False, groups=[medical.pk])
    url = lambda g: reverse("administration:group", args=[g.pk])  # noqa: E731
    offer.post(url(trial), {"action": "add", "email": "alice@example.com"})
    assert trial.members.filter(pk=alice.pk).exists()  # a group without medical functions: the right is enough
    page = offer.get(url(medical))
    assert not page.context["may"] and 'action" value="add' not in page.content.decode()
    assert offer.post(url(medical), {"action": "add", "email": "bob@example.com"}).status_code == 403
    assert offer.post(url(medical), {"action": "delete", "confirm": "yes"}).status_code == 403
    assert not medical.members.exists() and PersonGroup.objects.filter(pk=medical.pk).exists()
    boss.post(url(medical), {"action": "add", "email": "bob@example.com"})
    assert medical.members.filter(pk=bob.pk).exists()


def test_support_helps_people_but_cannot_do_more(make_user, totp_for):
    support = signed_in_admin(make_user, totp_for, "support@example.com", roles=["Support"])
    alice = make_user()
    assert support.get(reverse("administration:users")).status_code == 200
    assert act(support, alice, "lock").status_code == 302
    alice.refresh_from_db()
    assert not alice.is_active
    assert act(support, alice, "unlock").status_code == 302
    assert act(support, alice, "delete", confirm=True).status_code == 403
    assert act(support, alice, "make_admin", confirm=True).status_code == 403
    assert support.get(reverse("administration:security")).status_code == 403
    assert support.get(reverse("administration:roles")).status_code == 403
    invite = support.get(reverse("administration:invite"))
    assert "is_staff" not in invite.context["form"].fields  # cannot create administration accounts


def test_audit_role_reads_but_does_not_change(make_user, totp_for):
    audit = signed_in_admin(make_user, totp_for, "audit@example.com", roles=["Prüfung"])
    alice = make_user()
    page = audit.get(reverse("administration:security"))
    assert page.status_code == 200 and not page.context["can_change"]
    response = audit.post(reverse("administration:security"), {"session_idle_minutes": 10, "session_max_hours": 2})
    assert response.status_code == 403
    assert audit.get(reverse("administration:security_log")).status_code == 200
    assert act(audit, alice, "lock").status_code == 403


def test_security_role_changes_settings(make_user, totp_for):
    sec = signed_in_admin(make_user, totp_for, "sec@example.com", roles=["Sicherheit"])
    response = sec.post(
        reverse("administration:security"),
        {
            "require_mfa_for_all": "on",
            "check_breached_passwords": "on",
            "session_idle_minutes": 15,
            "session_max_hours": 8,
        },
    )
    assert response.status_code == 302


def test_full_admin_creates_assigns_and_deletes_roles(make_user, totp_for):
    boss = signed_in_admin(make_user, totp_for, "boss@example.com", superuser=True)
    helper = make_user("helper@example.com", staff=True)
    response = boss.post(
        reverse("administration:role_new"),
        {
            "name": "Einladen",
            "description": "Nur einladen",
            "permissions": ["accounts.view_user", "accounts.invite_user"],
        },
    )
    assert response.url == reverse("administration:roles")
    role = AdminRole.objects.get(group__name="Einladen")
    assert not role.predefined and role.group.permissions.count() == 2
    boss.post(reverse("administration:user_roles", args=[helper.pk]), {"roles": [str(role.pk)]})
    assert list(helper.groups.values_list("name", flat=True)) == ["Einladen"]
    assert SecurityEvent.objects.filter(kind="roles_changed", user=helper, actor=boss.account).exists()
    assert LogEntry.objects.filter(object_id=str(helper.pk), change_message__startswith="roles:").exists()
    boss.post(reverse("administration:role_delete", args=[role.pk]))
    assert not Group.objects.filter(name="Einladen").exists()
    predefined = AdminRole.objects.get(group__name="Support")
    boss.post(reverse("administration:role_delete", args=[predefined.pk]))
    assert Group.objects.filter(name="Support").exists()


def test_role_names_are_unique(make_user, totp_for):
    boss = signed_in_admin(make_user, totp_for, "boss@example.com", superuser=True)
    response = boss.post(reverse("administration:role_new"), {"name": "support", "permissions": []})
    assert response.status_code == 200 and AdminRole.objects.filter(group__name__iexact="support").count() == 1


def test_only_full_admins_assign_roles_and_not_to_themselves_away(make_user, totp_for):
    support = signed_in_admin(make_user, totp_for, "support@example.com", roles=["Support"])
    assert (
        support.post(
            reverse("administration:user_roles", args=[support.account.pk]), {"all_permissions": "yes"}
        ).status_code
        == 403
    )
    boss = signed_in_admin(make_user, totp_for, "boss@example.com", superuser=True)
    boss.post(reverse("administration:user_roles", args=[boss.account.pk]), {})
    boss.account.refresh_from_db()
    assert boss.account.is_superuser


def test_roles_only_for_administration_accounts(make_user, totp_for):
    boss = signed_in_admin(make_user, totp_for, "boss@example.com", superuser=True)
    alice = make_user()
    support = AdminRole.objects.get(group__name="Support")
    boss.post(reverse("administration:user_roles", args=[alice.pk]), {"roles": [str(support.pk)]})
    assert not alice.groups.exists()


def test_user_account_with_a_role_still_cannot_administrate(client, make_user):
    from django.db import IntegrityError, transaction

    alice = make_user()
    with pytest.raises(IntegrityError), transaction.atomic():  # the database refuses the role (ADR-0142)
        alice.groups.set(Group.objects.filter(name="Verwaltung"))
    login(client, "alice@example.com")
    assert client.get(reverse("administration:users")).status_code == 403


def test_an_admin_account_stays_one(make_user, totp_for):
    """ADR-0142: there is no "make user account" any more; the kind never changes."""
    boss = signed_in_admin(make_user, totp_for, "boss@example.com", superuser=True)
    helper = make_user("helper@example.com", staff=True)
    helper.groups.set(Group.objects.filter(name="Support"))
    assert act(boss, helper, "make_user", confirm=True).status_code == 403
    helper.refresh_from_db()
    assert helper.is_staff and helper.groups.exists()


def test_navigation_shows_only_what_the_role_allows(make_user, totp_for):
    audit = signed_in_admin(make_user, totp_for, "audit@example.com", roles=["Prüfung"])
    page = audit.get(reverse("administration:index")).content.decode()
    assert reverse("administration:logs") in page and reverse("administration:roles") not in page  # logs (ADR-0148)
    assert reverse("administration:invite") not in page

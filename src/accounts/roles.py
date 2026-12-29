"""
Administration roles (ADR-0014, ADR-0150).

The rights an administration account can have, grouped by area, and the predefined roles. Roles are Django groups;
the rights are Django permissions. Above all roles are the owners (``is_superuser``): only they assign roles and
change them, otherwise someone allowed to manage roles could give themselves every right.
"""

from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext_noop

# The rights that make sense in kindly's administration, by area (ADR-0150): (area key, area name, rights), each
# right (permission "app_label.codename", label). Other Django permissions exist but are not offered for roles.
# What only owners (is_superuser) may do is not a right here at all: roles and administration accounts, deleting
# accounts, switching the medical functions, the members of groups that get medical functions, the approval rule
# for building blocks. Whoever could hand out such a right could otherwise give themselves everything.
AREAS = [
    (
        "accounts",
        _("Accounts"),
        [
            ("accounts.view_user", _("See accounts")),
            ("accounts.invite_user", _("Invite people and resend invitations")),
        ],
    ),
    (
        "help",
        _("Help with accounts"),
        [
            ("accounts.lock_user", _("Lock and unlock accounts")),
            ("accounts.end_user_sessions", _("Sign out the sessions of accounts")),
            ("accounts.send_password_reset", _("Send a link to set a new password")),
            ("accounts.remove_second_factor", _("Remove a lost second factor")),
            ("accounts.add_accountnote", _("Write notes on accounts (why something was done; never health data)")),
        ],
    ),
    (
        "professionals",
        _("Professional accounts"),
        [
            ("accounts.review_professional", _("Check and approve professional accounts")),
        ],
    ),
    (
        "security",
        _("Security"),
        [
            ("accounts.view_securitypolicy", _("See the security settings")),
            ("accounts.change_securitypolicy", _("Change the security settings")),
        ],
    ),
    (
        "logs",
        _("Logs"),
        [
            ("accounts.view_securityevent", _("Read the security log")),
            ("accounts.view_auditevent", _("Read the audit log (what the administration did and looked at)")),
            ("core.view_opsevent", _("Read the operations log (synchronisation, jobs, mails, errors; no person)")),
        ],
    ),
    (
        "offer",
        _("Offer"),
        [
            ("modules.view_cataloguepolicy", _("See the building blocks and themes")),
            ("modules.switch_block", _("Activate, deactivate and withdraw building blocks and themes")),
            ("modules.install_block", _("Install and delete building blocks and themes")),
            ("modules.approve_block", _("Approve or reject changes of building blocks and themes asked for by others")),
        ],
    ),
    (
        "groups",
        _("Groups of people"),
        [
            ("accounts.view_persongroup", _("See the groups of people")),
            ("accounts.add_persongroup", _("Create groups of people")),
            ("accounts.change_persongroup", _("Add people to groups and take them out")),
            ("accounts.delete_persongroup", _("Delete groups of people")),
        ],
    ),
    (
        "medical",
        _("Medical functions"),
        [
            ("core.view_medicalpart", _("See which medical functions are on and for whom")),
        ],
    ),
    (
        "operation",
        _("Operation"),
        [
            ("notices.view_announcement", _("See the announcements and the maintenance mode")),
            ("notices.add_announcement", _("Create announcements")),
            ("notices.change_announcement", _("Change and end announcements")),
            ("notices.delete_announcement", _("Delete announcements")),
            ("notices.switch_maintenance", _("Switch the maintenance mode on and off")),
            ("sources.view_schedule", _("See the schedule and the state of the data sources")),
            ("sources.change_schedule", _("Change the schedule")),
            ("sources.pause_source", _("Pause data sources for everybody and resume them")),
            ("sources.view_servicekey", _("See which keys of services are set (never the keys)")),
            ("sources.change_servicekey", _("Enter and remove keys of services (Kagi, Polar, Google, Microsoft)")),
            ("accounts.change_deadline", _("Enter deadlines (client secrets, the domain ...)")),
            ("accounts.preview_mail", _("See the mail templates and send a test mail to oneself")),
        ],
    ),
    (
        "privacy",
        _("Privacy"),
        [
            ("accounts.view_datarequest", _("See requests under the GDPR (who asked for what)")),
            ("accounts.change_datarequest", _("Note requests under the GDPR and what was done")),
            ("accounts.view_breach", _("See the register of data breaches")),
            ("accounts.change_breach", _("Note data breaches and their handling")),
        ],
    ),
    (
        "content",
        _("Content"),
        [
            ("health.view_concept", _("See the catalogue of quantities")),
            ("health.change_concept", _("Add and change own catalogue entries")),
            ("assistant.view_knowledge", _("See the shared research knowledge of the assistant")),
            ("assistant.change_knowledge", _("Approve entries of the shared research knowledge and take them out")),
        ],
    ),
    (
        "reports",
        _("Reports from the beta"),
        [
            ("feedback.view_feedback", _("Read reports from the beta (their page images can show health values)")),
            ("feedback.change_feedback", _("Sort reports and note what happens with them")),
        ],
    ),
    (
        "use",
        _("Use"),
        [
            ("core.view_usagecount", _("See how many accounts use what (only sums, no person)")),
        ],
    ),
]
ADMIN_PERMISSIONS = [right for _key, _name, rights in AREAS for right in rights]
ADMIN_PERMISSION_CODES = [code for code, _label in ADMIN_PERMISSIONS]

# Rights to give with care: the role editor marks them with the reason.
SENSITIVE = {
    "accounts.send_password_reset": _("opens the way back into an account: only after checking the identity"),
    "accounts.remove_second_factor": _("opens the way back into an account: only after checking the identity"),
    "accounts.change_securitypolicy": _("weakens or strengthens the protection of every account"),
    "accounts.view_auditevent": _("shows which accounts the administration looked at"),
    "accounts.change_persongroup": _("members of a group get the building blocks and themes on trial for it"),
    "notices.switch_maintenance": _("closes the whole site for everybody"),
    "sources.pause_source": _("stops fetching from a service for everybody who uses it"),
    "sources.change_servicekey": _("a key opens or closes a service for everybody"),
    "accounts.view_datarequest": _("shows who asked for their data or its erasure"),
    "feedback.view_feedback": _("page images can show health values of the person reporting"),
}


def _view_rights() -> list[str]:
    return [code for code in ADMIN_PERMISSION_CODES if code.split(".", 1)[1].startswith("view_")]


# The predefined roles belong to the release (ADR-0150): key -> (name, description, rights). Every migrate brings
# name, description and rights in line with this; they cannot be edited in the administration, only copied into a
# role of one's own, which no update touches. Descriptions are stored untranslated and translated when shown.
PREDEFINED_ROLES = {
    "support": (
        "Support",
        gettext_noop(
            "Help people back into their account: see and invite accounts, lock and unlock, sign out sessions, "
            "send a link for a new password, remove a lost second factor, note why; read the security log."
        ),
        [
            "accounts.view_user",
            "accounts.invite_user",
            "accounts.lock_user",
            "accounts.end_user_sessions",
            "accounts.send_password_reset",
            "accounts.remove_second_factor",
            "accounts.add_accountnote",
            "accounts.view_securityevent",
        ],
    ),
    "professionals": (
        "Fachkonten-Prüfung",
        gettext_noop("Check professional accounts and approve them or not; see accounts."),
        ["accounts.view_user", "accounts.review_professional"],
    ),
    "security": (
        "Sicherheit",
        gettext_noop(
            "Look after security: security settings, all three logs, lock accounts and sign out sessions, the register "
            "of data breaches."
        ),
        [
            "accounts.view_user",
            "accounts.lock_user",
            "accounts.end_user_sessions",
            "accounts.view_securitypolicy",
            "accounts.change_securitypolicy",
            "accounts.view_securityevent",
            "accounts.view_auditevent",
            "core.view_opsevent",
            "accounts.view_breach",
            "accounts.change_breach",
        ],
    ),
    "operation": (
        "Betrieb",
        gettext_noop(
            "Keep things running: announcements, the maintenance mode, the schedule, pausing data sources, deadlines, "
            "the mail templates and the operations log."
        ),
        [
            "notices.view_announcement",
            "notices.add_announcement",
            "notices.change_announcement",
            "notices.delete_announcement",
            "notices.switch_maintenance",
            "sources.view_schedule",
            "sources.change_schedule",
            "sources.pause_source",
            "sources.view_servicekey",
            "sources.change_servicekey",
            "accounts.change_deadline",
            "accounts.preview_mail",
            "core.view_opsevent",
        ],
    ),
    "offer": (
        "Angebot",
        gettext_noop(
            "Look after the offer: install, activate, withdraw and delete building blocks and themes, try them out with "
            "groups of people (not groups that get medical functions)."
        ),
        [
            "modules.view_cataloguepolicy",
            "modules.switch_block",
            "modules.install_block",
            "accounts.view_persongroup",
            "accounts.add_persongroup",
            "accounts.change_persongroup",
            "accounts.delete_persongroup",
        ],
    ),
    "content": (
        "Inhalte",
        gettext_noop(
            "Look after the content: the catalogue of quantities and the shared research knowledge of the assistant."
        ),
        ["health.view_concept", "health.change_concept", "assistant.view_knowledge", "assistant.change_knowledge"],
    ),
    "reports": (
        "Rückmeldungen",
        gettext_noop("Read and sort the reports from the beta; their page images can show health values."),
        ["feedback.view_feedback", "feedback.change_feedback"],
    ),
    "privacy": (
        "Datenschutz",
        gettext_noop(
            "Look after privacy: requests under the GDPR that came by mail, letter or phone, the register of data "
            "breaches; see accounts and read the security and the audit log."
        ),
        [
            "accounts.view_user",
            "accounts.view_datarequest",
            "accounts.change_datarequest",
            "accounts.view_breach",
            "accounts.change_breach",
            "accounts.view_securityevent",
            "accounts.view_auditevent",
        ],
    ),
    "audit": (
        "Prüfung",
        gettext_noop(
            "Read only, for audits: everything the administration can see, with all logs, except reports and "
            "research knowledge; changes nothing."
        ),
        [c for c in _view_rights() if c not in ("feedback.view_feedback", "assistant.view_knowledge")],
    ),
    "admin": (
        "Verwaltung",
        gettext_noop(
            "Every right of the administration. What only owners can do stays with them: roles and administration "
            "accounts, deleting accounts, the medical functions."
        ),
        ADMIN_PERMISSION_CODES,
    ),
}


def permission_objects(codes):
    from django.contrib.auth.models import Permission

    wanted = {tuple(c.split(".", 1)) for c in codes}
    return [
        p for p in Permission.objects.select_related("content_type") if (p.content_type.app_label, p.codename) in wanted
    ]


def ensure_predefined_roles(using="default", **kwargs) -> None:
    """post_migrate: bring the predefined roles in line with the release (ADR-0150): name, description, rights.
    Roles of one's own are never touched. A role of one's own that already has the name keeps it; the predefined
    one is then called "<name> (kindly)"."""
    from django.contrib.auth.models import Group

    if using != "default":
        return  # roles live in the accounts database

    from django.apps import apps
    from django.contrib.auth.management import create_permissions
    from django.db import transaction

    from .models import AdminRole

    # Permissions of apps migrated after this one (e.g. health) do not exist
    # yet on a fresh database; create them first (idempotent).
    for app_config in apps.get_app_configs():
        create_permissions(app_config, verbosity=0, using=using)

    with transaction.atomic(using=using):
        for key, (name, description, codes) in PREDEFINED_ROLES.items():
            role = AdminRole.objects.select_related("group").filter(key=key).first()
            taken = Group.objects.filter(name=name).exclude(kindly_role__key=key).exists()
            wanted = f"{name} (kindly)" if taken else name
            if role is None:
                group, _created = Group.objects.get_or_create(name=wanted)
                role = AdminRole.objects.create(group=group, key=key, predefined=True, description=description)
            group = role.group
            if group.name != wanted and not Group.objects.filter(name=wanted).exclude(pk=group.pk).exists():
                group.name = wanted
                group.save(update_fields=["name"])
            if role.description != description or not role.predefined:
                role.description, role.predefined = description, True
                role.save(update_fields=["description", "predefined"])
            rights = permission_objects(codes)
            if {p.pk for p in rights} != set(group.permissions.values_list("pk", flat=True)):
                group.permissions.set(rights)


def predefined_names() -> dict[str, str]:
    """key -> the name the role has here (normally the one in PREDEFINED_ROLES)."""
    from .models import AdminRole

    return dict(AdminRole.objects.filter(key__isnull=False).values_list("key", "group__name"))

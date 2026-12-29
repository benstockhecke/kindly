"""ADR-0147: the right to send a link for a new password; the predefined roles "Support" and "Volle Verwaltung" of
an existing installation get it once."""

from django.db import migrations, models

ROLES = ("Support", "Volle Verwaltung")


def give(apps, schema_editor):
    db = schema_editor.connection.alias
    Group = apps.get_model("auth", "Group")
    AdminRole = apps.get_model("accounts", "AdminRole")
    if not Group.objects.using(db).filter(name__in=ROLES).exists():
        return
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")
    ct, _ = ContentType.objects.using(db).get_or_create(app_label="accounts", model="user")
    perm, _ = Permission.objects.using(db).get_or_create(
        content_type=ct, codename="send_password_reset", defaults={"name": "Send a link to set a new password"}
    )
    for group in Group.objects.using(db).filter(name__in=ROLES):
        if AdminRole.objects.using(db).filter(group=group, predefined=True).exists():
            group.permissions.add(perm)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0029_person_group")]

    operations = [
        migrations.AlterModelOptions(
            name="user",
            options={
                "permissions": [
                    ("invite_user", "Invite people and resend invitations"),
                    ("lock_user", "Lock and unlock accounts"),
                    ("end_user_sessions", "Sign out the sessions of accounts"),
                    ("remove_second_factor", "Remove a lost second factor"),
                    ("send_password_reset", "Send a link to set a new password"),
                    ("review_professional", "Check and approve professional accounts"),
                ],
                "verbose_name": "user",
                "verbose_name_plural": "users",
            },
        ),
        migrations.AlterField(
            model_name="securityevent",
            name="kind",
            field=models.CharField(
                choices=[
                    ("login", "signed in"),
                    ("login_failed", "sign-in failed"),
                    ("mfa_failed", "wrong second-factor code"),
                    ("logout", "signed out"),
                    ("session_expired", "signed out automatically (inactivity or maximum length)"),
                    ("reauthenticated", "confirmed with password or second factor"),
                    ("password_set", "password set"),
                    ("password_changed", "password changed"),
                    ("password_reset", "password reset by email link"),
                    ("email_added", "email address added"),
                    ("email_removed", "email address removed"),
                    ("email_changed", "primary email address changed"),
                    ("email_confirmed", "email address confirmed"),
                    ("mfa_added", "second factor set up"),
                    ("mfa_removed", "second factor removed"),
                    ("mfa_reset", "recovery codes renewed"),
                    ("sessions_ended", "sessions signed out"),
                    ("export", "data exported"),
                    ("deletion_requested", "account deletion requested"),
                    ("invited", "invited"),
                    ("locked", "account locked"),
                    ("unlocked", "account unlocked"),
                    ("deleted", "account deleted"),
                    ("type_changed", "account type changed"),
                    ("roles_changed", "roles changed"),
                    ("settings_changed", "security settings changed"),
                    ("professional_held", "professional account held for review"),
                    ("professional_approved", "professional account approved"),
                    ("professional_rejected", "professional account rejected"),
                    ("proxy_started", "acting for someone else started (proxy)"),
                    ("proxy_ended", "acting for someone else ended (proxy)"),
                    ("password_reset_sent", "link for a new password sent by the administration"),
                ],
                max_length=30,
                verbose_name="event",
            ),
        ),
        migrations.RunPython(give, migrations.RunPython.noop),
    ]

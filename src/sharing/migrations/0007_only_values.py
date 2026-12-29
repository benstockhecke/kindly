"""
ADR-0037: an area can be shared whole (the default) or only with chosen
values. Every read policy for shared data gets the same rule:

* a value (observation, episode by its concept) is visible if one of its
  areas is shared and that area is either whole or the value is chosen;
* raw data is visible only if none of its data type's areas is limited
  (a raw record holds all values of its data type);
* the grouping of nights and trainings (linking_choice, episode_link) only
  if its area is whole or a chosen value is an episode of that area.

Only the sharing person changes the two new columns (guard trigger).
"""

from django.contrib.postgres.fields import ArrayField
from django.db import migrations, models

ACCOUNT = """s.subject_id = {table}.subject_id
    AND s.grantee_id = kindly_current_subject_id()
    AND s.revoked_at IS NULL
    AND (s.valid_until IS NULL OR s.valid_until > now())"""
LINK = """s.id = kindly_current_guest_share_id()
    AND s.kind = 'link'
    AND s.subject_id = {table}.subject_id
    AND s.revoked_at IS NULL
    AND s.valid_until > now()
    AND s.failed_attempts < 10
    AND s.token_hash = NULLIF(current_setting('kindly.link_token', true), '')"""

OLD_VALUE = "c.domains && s.domains"
NEW_VALUE = """EXISTS (SELECT 1 FROM unnest(c.domains) AS a(d)
                 WHERE a.d = ANY(s.domains) AND (NOT a.d = ANY(s.limited_domains) OR c.code = ANY(s.only_values)))"""


def value_policy(name, table, column, active, rule):
    return f"""CREATE POLICY {name} ON {table} FOR SELECT TO kindly_web
        USING (subject_id = kindly_current_viewing_subject_id() AND EXISTS (
          SELECT 1 FROM share s JOIN concept c ON c.code = {table}.{column}
          WHERE {active.format(table=table)} AND {rule}))"""


OLD_RAW = """EXISTS (SELECT 1 FROM data_type_domain d WHERE d.source = raw_record.source
                 AND d.data_type = raw_record.data_type AND d.domain = ANY(s.domains))"""
NEW_RAW = (
    OLD_RAW
    + """ AND NOT EXISTS (SELECT 1 FROM data_type_domain d WHERE d.source = raw_record.source
                 AND d.data_type = raw_record.data_type AND d.domain = ANY(s.limited_domains))"""
)


def raw_policy(name, active, rule):
    return f"""CREATE POLICY {name} ON raw_record FOR SELECT TO kindly_web
        USING (subject_id = kindly_current_viewing_subject_id() AND EXISTS (
          SELECT 1 FROM share s WHERE {active.format(table="raw_record")} AND {rule}))"""


def linking_policy(table, new):
    rule = f"{table}.kind = ANY(s.domains)"
    if new:
        rule += f""" AND (NOT {table}.kind = ANY(s.limited_domains) OR EXISTS (
            SELECT 1 FROM concept c WHERE c.code = ANY(s.only_values) AND c.kind = 'episode'
              AND {table}.kind = ANY(c.domains)))"""
    return f"""CREATE POLICY shared_read ON {table} FOR SELECT TO kindly_web
        USING (subject_id = kindly_current_viewing_subject_id() AND EXISTS (
          SELECT 1 FROM share s WHERE {ACCOUNT.format(table=table)} AND {rule}))"""


def policies(new: bool) -> list[str]:
    value, raw = (NEW_VALUE, NEW_RAW) if new else (OLD_VALUE, OLD_RAW)
    result = []
    for table, column in [("observation", "concept"), ("episode", "kind")]:
        result.append(value_policy("shared_read", table, column, ACCOUNT, value))
        result.append(value_policy("guest_read", table, column, LINK, value))
    result.append(raw_policy("shared_read", ACCOUNT, raw))
    result.append(raw_policy("guest_read", LINK, raw))
    result += [linking_policy(t, new) for t in ("linking_choice", "episode_link")]
    return result


DROP = [
    f"DROP POLICY IF EXISTS {name} ON {table}"
    for table, name in [
        ("observation", "shared_read"),
        ("observation", "guest_read"),
        ("episode", "shared_read"),
        ("episode", "guest_read"),
        ("raw_record", "shared_read"),
        ("raw_record", "guest_read"),
        ("linking_choice", "shared_read"),
        ("episode_link", "shared_read"),
    ]
]

GUARD = """CREATE OR REPLACE FUNCTION kindly_share_guard() RETURNS trigger LANGUAGE plpgsql AS $$
       BEGIN
         IF current_user <> 'kindly_owner' AND kindly_current_subject_id() IS DISTINCT FROM OLD.subject_id THEN
           IF (NEW.subject_id, NEW.kind, NEW.label, NEW.role, NEW.domains, NEW.items, NEW.valid_until,
               NEW.token_hash, NEW.code_hash, NEW.grantee_hmac, NEW.consent_version, NEW.focus::text{new_extra})
              IS DISTINCT FROM
              (OLD.subject_id, OLD.kind, OLD.label, OLD.role, OLD.domains, OLD.items, OLD.valid_until,
               OLD.token_hash, OLD.code_hash, OLD.grantee_hmac, OLD.consent_version, OLD.focus::text{old_extra})
              OR NEW.failed_attempts < OLD.failed_attempts
              OR (OLD.revoked_at IS NOT NULL AND NEW.revoked_at IS DISTINCT FROM OLD.revoked_at) THEN
             RAISE EXCEPTION 'permission denied: only the sharing person changes a share' USING ERRCODE = '42501';
           END IF;
         END IF;
         RETURN NEW;
       END $$"""
NEW_GUARD = GUARD.format(
    new_extra=", NEW.limited_domains, NEW.only_values", old_extra=", OLD.limited_domains, OLD.only_values"
)
OLD_GUARD = GUARD.format(new_extra="", old_extra="")


class Migration(migrations.Migration):
    dependencies = [("sharing", "0006_focus_requests"), ("health", "0007_sourcepriority")]

    operations = [
        migrations.AddField(
            model_name="share",
            name="limited_domains",
            field=ArrayField(models.CharField(max_length=20), blank=True, default=list),
        ),
        migrations.AddField(
            model_name="share",
            name="only_values",
            field=ArrayField(models.CharField(max_length=64), blank=True, default=list),
        ),
        migrations.RunSQL([NEW_GUARD, *DROP, *policies(True)], [OLD_GUARD, *DROP, *policies(False)]),
    ]

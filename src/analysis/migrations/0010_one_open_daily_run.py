"""
DA-10 / ZUG-06 (data architecture review 2026-12-08, ADR-0112): at most one
open daily order per person and recipe. Duplicates are removed first (the
oldest open order stays). The owner sees rows only in a subject's context
(FORCE), so the cleanup lifts FORCE inside this migration's transaction.
"""

from django.db import migrations, models

CLEANUP = """
ALTER TABLE analysis_run NO FORCE ROW LEVEL SECURITY;
DELETE FROM analysis_run a USING analysis_run b
 WHERE a.subject_id = b.subject_id AND a.recipe = b.recipe
   AND a.requested_by = 'auto' AND b.requested_by = 'auto'
   AND a.status IN ('queued', 'running') AND b.status IN ('queued', 'running')
   AND a.id > b.id;
ALTER TABLE analysis_run FORCE ROW LEVEL SECURITY;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("analysis", "0009_database_defaults"),
    ]

    operations = [
        migrations.RunSQL(CLEANUP, migrations.RunSQL.noop),
        migrations.AddConstraint(
            model_name="analysisrun",
            constraint=models.UniqueConstraint(
                condition=models.Q(("requested_by", "auto"), ("status__in", ["queued", "running"])),
                fields=("subject", "recipe"),
                name="analysis_run_auto_open",
            ),
        ),
    ]

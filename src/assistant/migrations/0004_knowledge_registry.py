"""Shared knowledge after ADR-0101: where the record was checked, and which
API keys found it. Existing entries are re-sorted:

* statements that fail the new check in code are taken out (and never come back),
* entries looked up by DOI may have come from Crossref: no registry, so they
  are not used until the researcher finds them again and PubMed lists them,
* confirmations so far may have come from one person asking twice: only an
  approval by the administration counts from now on.
"""

from django.db import migrations, models


def resort(apps, schema_editor):
    from assistant.knowledge import claim_ok

    Knowledge = apps.get_model("assistant", "Knowledge")
    for item in Knowledge.objects.all():
        item.registry = {"pmid": "pubmed", "nice": "nice"}.get(item.source_kind, "")
        item.sightings = 1
        item.seen_by = ""
        if not claim_ok(item.claim):
            item.status = "removed"
        item.save(update_fields=["registry", "sightings", "seen_by", "status"])


class Migration(migrations.Migration):
    dependencies = [
        ("assistant", "0003_knowledge_confirmation"),
    ]

    operations = [
        migrations.AddField(
            model_name="knowledge",
            name="registry",
            field=models.CharField(blank=True, db_default="", default="", max_length=12),
        ),
        migrations.AddField(
            model_name="knowledge",
            name="seen_by",
            field=models.CharField(blank=True, db_default="", default="", max_length=80),
        ),
        migrations.RunPython(resort, migrations.RunPython.noop),
    ]

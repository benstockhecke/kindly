"""ADR-0049: the area "medication" can be shared."""

import django.contrib.postgres.fields
from django.db import migrations, models

DOMAINS = [
    ("training", "Training"),
    ("activity", "Movement"),
    ("body", "Body"),
    ("vitals", "Vital signs (pulse, HRV, SpO2, VO2 max)"),
    ("stress", "Stress and recovery"),
    ("sleep", "Sleep"),
    ("breathing", "Breathing therapy (CPAP)"),
    ("nutrition", "Nutrition"),
    ("lab", "Laboratory values"),
    ("medication", "Medications (plan, intake, side effects)"),
    ("mind", "Wellbeing (diary: mood, energy, tension, skills, activities)"),
    ("mind_urges", "Urges and self-harm (diary)"),
]


class Migration(migrations.Migration):
    dependencies = [("sharing", "0009_domains_choices")]

    operations = [
        migrations.AlterField(
            model_name="share",
            name="domains",
            field=django.contrib.postgres.fields.ArrayField(
                base_field=models.CharField(choices=DOMAINS, max_length=20)
            ),
        ),
    ]

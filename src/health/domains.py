"""
Areas of the data (ADR-0007, section 6; ADR-0014; ADR-0098): the vocabulary
every data type of every source uses (``DataType.domains``). Sharing builds
on it (a share grants reading the data of chosen areas), so do the pages
that filter by area.
"""

from django.utils.translation import gettext_lazy as _

DOMAINS = {
    "training": _("Training"),
    "activity": _("Movement"),
    "body": _("Body"),
    "vitals": _("Vital signs (pulse, HRV, SpO2, VO2 max)"),
    "stress": _("Stress and recovery"),
    "sleep": _("Sleep"),
    "breathing": _("Breathing therapy (CPAP)"),
    "nutrition": _("Nutrition"),
    "habits": _("Habits (kept, skipped, missed)"),
    "environment": _("Weather and daylight at your place"),
    "lab": _("Laboratory values"),
    "medication": _("Medications and supplements (plan, intake, side effects)"),
    "mind": _("Wellbeing (diary: mood, energy, tension, skills, activities)"),
    "women": _("Women's health (cycle, pregnancy, menopause)"),
    "men": _("Men's health (night-time passing of water, prostate, erection)"),
    # Zielgruppen Z2, Z8 (ADR-0124): apart from nutrition, so that a share with a dietitian does not show it.
    "consumption": _("Alcohol and tobacco (drinks, stop date, cravings)"),
    # Zielgruppen Z11 (ADR-0133), only with KINDLY_GLUCOSE
    "glucose": _("Glucose from a sensor (course, own target range)"),
    # Never suggested by a role: chosen on its own (ADR-0042).
    "mind_urges": _("Urges and self-harm (diary)"),
}

# Short names for filters, headings and chips (ADR-0060); the long ones say
# what an area holds, where one chooses what to share.
SHORT = {
    "training": _("Training"),
    "activity": _("Movement"),
    "body": _("Body"),
    "vitals": _("Vital signs"),
    "stress": _("Stress"),
    "sleep": _("Sleep"),
    "breathing": _("CPAP"),
    "nutrition": _("Nutrition"),
    "habits": _("Habits"),
    "environment": _("Weather"),
    "lab": _("Laboratory"),
    "medication": _("Medications"),
    "mind": _("Wellbeing"),
    "women": _("Women's health"),
    "men": _("Men's health"),
    "consumption": _("Alcohol and tobacco"),
    "glucose": _("Glucose"),
    "mind_urges": _("Urges"),
}

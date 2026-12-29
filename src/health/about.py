"""What a value says, in one or two plain sentences (request, 2026-12-08: "Was soll dieser Wert aussagen?").

Only for values whose name does not explain itself: device scores, CPAP figures, estimates. Shown on the value's
page and as a tooltip in the lists. German and English here like the names in the catalogue (they are data, not
interface text)."""

from __future__ import annotations

from django.utils.translation import get_language

ABOUT: dict[str, tuple[str, str]] = {
    "kindly:stress.avg": (
        "Garmin schätzt aus dem Puls und seiner Variabilität, wie stark dein Körper angespannt ist. 0–25 Ruhe, "
        "26–50 leicht, 51–75 mittel, 76–100 stark. Das ist die Reaktion des Körpers, nicht, wie gestresst du dich "
        "fühlst; auch Krankheit, Alkohol oder Hitze erhöhen ihn.",
        "Garmin estimates from your pulse and its variability how tense your body is. 0–25 rest, 26–50 mild, 51–75 "
        "medium, 76–100 strong. It is the body's reaction, not how stressed you feel; illness, alcohol or heat raise "
        "it as well.",
    ),
    "kindly:stress.max": (
        "Der höchste Garmin-Stresswert des Tages (0–100).",
        "The highest Garmin stress score of the day (0–100).",
    ),
    "kindly:stress.rest_minutes": (
        "Wie lange dein Körper laut Garmin an diesem Tag in Ruhe war (Stresswert 0–25), Schlaf eingeschlossen.",
        "How long your body was at rest that day according to Garmin (stress score 0–25), sleep included.",
    ),
    "kindly:stress.low_minutes": (
        "Wie lange Garmin eine leichte Stressreaktion gemessen hat (26–50).",
        "How long Garmin measured a mild stress reaction (26–50).",
    ),
    "kindly:stress.medium_minutes": (
        "Wie lange Garmin eine mittlere Stressreaktion gemessen hat (51–75).",
        "How long Garmin measured a medium stress reaction (51–75).",
    ),
    "kindly:stress.high_minutes": (
        "Wie lange Garmin eine starke Stressreaktion gemessen hat (76–100).",
        "How long Garmin measured a strong stress reaction (76–100).",
    ),
    "kindly:stress.activity_minutes": (
        "Während du dich bewegst, berechnet Garmin keinen Stresswert. Diese Minuten zeigen daher vor allem, wie lange "
        "du an diesem Tag in Bewegung warst.",
        "While you move, Garmin computes no stress score. These minutes therefore mostly show how long you were moving "
        "that day.",
    ),
    "kindly:sleep.stress": (
        "Der mittlere Garmin-Stresswert während des Schlafs. Niedrig heißt: Der Körper hat sich in der Nacht erholt.",
        "The average Garmin stress score during sleep. Low means the body recovered at night.",
    ),
    "derived:stress_awake": (
        "Der Garmin-Stresswert nur für die wache Zeit, ohne den Schlaf. kindly schätzt ihn aus "
        "Tagesmittel und Schlafwert.",
        "The Garmin stress score for the waking time only, without sleep. kindly estimates it "
        "from the day's average and the value during sleep.",
    ),
    "kindly:body_battery.max": (
        "Garmins Schätzung deiner Energiereserve (0–100) aus Schlaf, HRV, Stress und Bewegung. Der Höchststand ist "
        "meist morgens erreicht und zeigt, wie gut du dich über Nacht aufgeladen hast.",
        "Garmin's estimate of your energy reserve (0–100) from sleep, HRV, stress and movement. The highest level is "
        "usually reached in the morning and shows how well you recharged overnight.",
    ),
    "kindly:body_battery.min": (
        "Der Tiefststand der Garmin-Energiereserve, meist am Abend.",
        "The lowest level of the Garmin energy reserve, usually in the evening.",
    ),
    "kindly:body_battery.charged": (
        "Wie viele Punkte die Energiereserve an diesem Tag zugelegt hat, vor allem im Schlaf.",
        "How many points the energy reserve gained that day, mostly in sleep.",
    ),
    "kindly:body_battery.drained": (
        "Wie viele Punkte die Energiereserve an diesem Tag verloren hat, durch Stress und Bewegung.",
        "How many points the energy reserve lost that day, through stress and movement.",
    ),
    "kindly:hrv.night_rmssd": (
        "Wie stark der Abstand zwischen zwei Herzschlägen schwankt, im Mittel der Nacht. Höher als bei dir üblich "
        "spricht meist für Erholung, niedriger für Belastung, Krankheit oder Alkohol. Vergleiche nur mit dir selbst.",
        "How much the time between two heartbeats varies, averaged over the night. Higher than usual for you mostly "
        "means recovery, lower means strain, illness or alcohol. Compare only with yourself.",
    ),
    "kindly:activity.moderate_minutes": (
        "Minuten, in denen du dich so bewegt hast, dass der Puls deutlich steigt "
        "(etwa zügiges Gehen). Die WHO empfiehlt 150 pro Woche.",
        "Minutes in which you moved so that your pulse rose clearly (such as brisk "
        "walking). The WHO recommends 150 a week.",
    ),
    "kindly:activity.vigorous_minutes": (
        "Minuten mit stark anstrengender Bewegung (etwa Laufen). Sie zählen für die WHO-Empfehlung doppelt.",
        "Minutes of vigorous exercise (such as running). They count double towards the WHO recommendation.",
    ),
    "kindly:vo2max": (
        "Wie viel Sauerstoff dein Körper bei voller Anstrengung höchstens aufnehmen kann, geschätzt aus "
        "Puls und Tempo. Ein gutes Maß für die Ausdauerfitness.",
        "How much oxygen your body can take up at most at full effort, estimated from pulse and pace. A "
        "good measure of aerobic fitness.",
    ),
    "kindly:training.load": (
        "Garmins Schätzung, wie stark eine Trainingseinheit den Körper beansprucht hat, aus Puls und Dauer.",
        "Garmin's estimate of how much a training session strained the body, from pulse and duration.",
    ),
    "kindly:training.aerobic_te": (
        "Wie stark die Einheit die Ausdauer verbessert hat: 0 keine Wirkung, 3 verbessernd, 5 überfordernd.",
        "How much the session improved endurance: 0 no effect, 3 improving, 5 overreaching.",
    ),
    "kindly:training.anaerobic_te": (
        "Wie stark die Einheit Kraft und Tempo bei kurzen, harten Belastungen verbessert hat (0–5).",
        "How much the session improved power and speed in short, hard efforts (0–5).",
    ),
    "kindly:sleep.score": (
        "Garmins Gesamtnote für die Nacht (0–100) aus Dauer, Schlafphasen, Unterbrechungen und Stress im Schlaf.",
        "Garmin's overall mark for the night (0–100) from duration, sleep "
        "stages, interruptions and stress during sleep.",
    ),
    "kindly:sleep.need": (
        "Wie viel Schlaf Garmin dir für die kommende Nacht empfiehlt, angepasst an Belastung, "
        "Nickerchen und die letzten Nächte.",
        "How much sleep Garmin recommends for the coming night, adjusted for strain, naps and the last nights.",
    ),
    "kindly:sleep.need_baseline": (
        "Garmins Grundwert für deinen Schlafbedarf, aus Alter und deinen Nächten, ohne die Anpassung an den Tag.",
        "Garmin's base value for your sleep need, from age and your nights, without the day's adjustment.",
    ),
    "kindly:polar.sleep_charge": (
        "Wie erholsam die Nacht im Vergleich zu deinen üblichen Nächten war (1 deutlich "
        "schlechter bis 5 deutlich besser).",
        "How restful the night was compared with your usual nights (1 much worse to 5 much better).",
    ),
    "kindly:polar.recharge_status": (
        "Polars Urteil, wie gut du dich über Nacht erholt hast, aus Schlaf und "
        "Nervensystem (1 sehr schlecht bis 6 sehr gut).",
        "Polar's verdict on how well you recovered overnight, from sleep and the nervous "
        "system (1 very poor to 6 very good).",
    ),
    "kindly:polar.ans_charge": (
        "Wie sehr sich das Nervensystem in den ersten Stunden der Nacht beruhigt hat, aus Puls, "
        "HRV und Atmung, verglichen mit sonst (−10 bis +10).",
        "How much the nervous system calmed down in the first hours of the night, from pulse, "
        "HRV and breathing, compared with usual (−10 to +10).",
    ),
    "kindly:polar.strain": (
        "Polars Maß für die Trainingsbelastung der letzten etwa 7 Tage.",
        "Polar's measure of the training strain of about the last 7 days.",
    ),
    "kindly:polar.tolerance": (
        "Wie viel Belastung du gewohnt bist, aus etwa den letzten 4 Wochen.",
        "How much strain you are used to, from about the last 4 weeks.",
    ),
    "kindly:polar.load_ratio": (
        "Belastung geteilt durch Belastbarkeit. Deutlich über 1 heißt: mehr als du gewohnt bist.",
        "Strain divided by tolerance. Clearly above 1 means more than you are used to.",
    ),
    "kindly:cpap.ahi": (
        "Wie oft pro Stunde die Atmung im Schlaf aussetzte oder deutlich flacher wurde, laut CPAP-Gerät.",
        "How often per hour breathing stopped or became much shallower during sleep, according to the CPAP device.",
    ),
    "kindly:cpap.oai": (
        "Atemaussetzer, bei denen die Atemwege verschlossen waren, pro Stunde.",
        "Breathing pauses in which the airways were blocked, per hour.",
    ),
    "kindly:cpap.cai": (
        "Atemaussetzer, bei denen der Körper nicht zu atmen versuchte, pro Stunde. Wenn sie zunehmen, "
        "mit der Ärztin oder dem Arzt besprechen.",
        "Breathing pauses in which the body did not try to breathe, per hour. If they increase, "
        "discuss them with your doctor.",
    ),
    "kindly:cpap.leak95": (
        "Wie viel Luft an der Maske entwich; 95 % der Nacht war es weniger. Hohe Werte deuten auf "
        "eine schlecht sitzende Maske.",
        "How much air escaped at the mask; for 95 % of the night it was less. High values point to "
        "a poorly fitting mask.",
    ),
    "kindly:cpap.pressure95": (
        "Ein Auto-CPAP-Gerät stellt den Druck die Nacht über selbst nach. Das ist der Druck, den es in 95 % der "
        "Therapiezeit nicht überschritt; nur kurz lag er darüber. Er zeigt, welcher Druck meistens nötig war.",
        "An automatic CPAP device adjusts the pressure through the night. This is the pressure it did not exceed for "
        "95 % of the therapy time; only briefly was it higher. It shows the pressure mostly needed.",
    ),
    "kindly:body.visceral_fat": (
        "Schätzung der Waage für das Fett um die inneren Organe, als Stufe. Nur mit sich selbst vergleichen.",
        "The scales' estimate of the fat around the inner organs, as a level. Compare only with yourself.",
    ),
}


# What rates a value: said only with the medical part "cpap_rating" (health.assess.rated, ADR-0193).
RATING = {
    "kindly:cpap.ahi": ("Unter 5 gilt als gut behandelt.", "Below 5 counts as well treated."),
}


def about(code: str, subject_id=None) -> str:
    from .assess import rated

    code = code.removeprefix("obs:")
    entry = ABOUT.get(code)
    if not entry:
        return ""
    language = 0 if (get_language() or "de").startswith("de") else 1
    if code in RATING and rated(code, subject_id):
        return f"{entry[language]} {RATING[code][language]}"
    return entry[language]

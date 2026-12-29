"""
The values as words in a German sentence (request, 2026-12-12: texts that "aufgrund des Namens eines Wertes grammatikalisch
und inhaltlich keinen Sinn ergeben"). The name of a value on a page ("HRV, Herzfrequenzvariabilität in der Nacht")
is a label; in a sentence it needs its article and no time of its own, because the sentence says when ("in derselben
Nacht"). Counted values are said as "die Zahl der …", so the verb is always singular and "höher" fits.

German only: the product speaks German (de, de_Formal). In another language the sentences keep their templates.

SUBJECT: code -> the value in the nominative with its article.
YES_NO: values that are yes or no on a day: (when it was yes, as the start of a sentence; the day as an event).
"""

from __future__ import annotations

from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.utils.translation import get_language

SUBJECT = {
    # derived
    "derived:cpap_share": "der Anteil des Schlafs mit CPAP-Maske",
    "derived:days_since_training": "die Zahl der Tage seit dem letzten Training",
    "derived:energy_balance": "die Energiebilanz",
    "derived:energy_balance_7d": "die Energiebilanz der letzten 7 Tage",
    "derived:energy_burn_gap": "der Unterschied zwischen dem Energieverbrauch laut Uhr und der Schätzung",
    "derived:energy_burned_weight": "der Energieverbrauch laut Tagebuch und Gewicht",
    "derived:sleep_irregularity_7d": "die Unregelmäßigkeit des Schlafs",
    "derived:sleep_onset": "die Einschlafzeit",
    "derived:sleep_wake": "die Aufwachzeit",
    "derived:stress_awake": "die körperliche Stressreaktion im Wachzustand",
    "derived:training_load_7d": "die Trainingszeit der letzten 7 Tage",
    # activity
    "obs:kindly:activity.active_minutes": "die aktive Zeit",
    "obs:kindly:activity.distance": "die zurückgelegte Strecke",
    "obs:kindly:activity.floors": "die Zahl der Stockwerke aufwärts",
    "obs:kindly:activity.moderate_minutes": "die Zeit mäßig anstrengender Bewegung",
    "obs:kindly:activity.vigorous_minutes": "die Zeit stark anstrengender Bewegung",
    "obs:loinc:41950-7": "die Zahl der Schritte",
    # alcohol, smoking, consumption
    "obs:kindly:alcohol.drinks": "die Zahl der Standardgläser",
    "obs:kindly:alcohol.grams": "die Alkoholmenge aus Getränken",
    "obs:kindly:nutrition.alcohol": "die Alkoholmenge",
    "obs:kindly:smoking.cigarettes": "die Zahl der Zigaretten",
    "obs:kindly:smoking.craving": "das Verlangen zu rauchen",
    "obs:kindly:recovery.used": "der Konsum",
    # body
    "obs:kindly:body.fat_navy": "der Körperfettanteil",
    "obs:kindly:body.fat_skinfold": "der Körperfettanteil",
    "obs:loinc:41982-0": "der Körperfettanteil",
    "obs:kindly:body.headache": "der Kopfschmerz",
    "obs:kindly:body.hip": "der Hüftumfang",
    "obs:kindly:body.neck": "der Halsumfang",
    "obs:kindly:body.pain": "der Schmerz",
    "obs:kindly:body.pain_interference": "die Beeinträchtigung durch Schmerz",
    "obs:kindly:body.pain_max": "der Höchstwert des Schmerzes am Tag",
    "obs:kindly:body.skeletal_muscle": "der Skelettmuskelanteil",
    "obs:kindly:body.stomach": "die Magen- und Darmbeschwerden",
    "obs:kindly:body.visceral_fat": "der Wert für Bauchinnenfett",
    "obs:kindly:body.waist_height": "das Verhältnis von Taille zu Größe",
    "obs:loinc:29463-7": "das Körpergewicht",
    "obs:loinc:8280-0": "der Taillenumfang",
    "obs:loinc:8302-2": "die Körpergröße",
    "obs:loinc:8310-5": "die Körpertemperatur",
    # Body Battery
    "obs:kindly:body_battery.charged": "das Aufladen der Energiereserve",
    "obs:kindly:body_battery.drained": "der Verbrauch der Energiereserve",
    "obs:kindly:body_battery.max": "der Höchststand der Energiereserve",
    "obs:kindly:body_battery.min": "der Tiefststand der Energiereserve",
    "obs:kindly:training.body_battery_change": "die Veränderung der Energiereserve durchs Training",
    # calendar, tasks, habits
    "obs:kindly:calendar.busy": "die Zeit mit Terminen",
    "obs:kindly:calendar.count": "die Zahl der Termine",
    "obs:kindly:calendar.evening": "die Zeit mit Terminen am Abend",
    "obs:kindly:tasks.done": "die Zahl der erledigten Aufgaben",
    "obs:kindly:tasks.open": "die Zahl der offenen Aufgaben",
    "obs:kindly:tasks.overdue": "die Zahl der überfälligen Aufgaben",
    "obs:kindly:habits.due": "die Zahl der fälligen Gewohnheiten",
    "obs:kindly:habits.kept": "die Zahl der eingehaltenen Gewohnheiten",
    # CPAP
    "obs:kindly:cpap.ahi": "die Zahl der Atemaussetzer pro Stunde",
    "obs:kindly:cpap.cai": "die Zahl der Atemaussetzer ohne Atemantrieb pro Stunde",
    "obs:kindly:cpap.csr_minutes": "die Zeit mit periodischer Atmung",
    "obs:kindly:cpap.events_central": "die Zahl der zentralen Atemaussetzer",
    "obs:kindly:cpap.events_hypopnea": "die Zahl der Hypopnoen",
    "obs:kindly:cpap.events_obstructive": "die Zahl der obstruktiven Atemaussetzer",
    "obs:kindly:cpap.events_unclassified": "die Zahl der nicht zugeordneten Atemaussetzer",
    "obs:kindly:cpap.leak95": "die Undichtigkeit der Maske",
    "obs:kindly:cpap.leak_large": "die Zeit mit großer Leckage",
    "obs:kindly:cpap.leak_median": "die Undichtigkeit der Maske",
    "obs:kindly:cpap.oai": "die Zahl der Atemaussetzer durch verschlossene Atemwege pro Stunde",
    "obs:kindly:cpap.pressure95": "der höchste übliche Maskendruck",
    "obs:kindly:cpap.pressure_median": "der Maskendruck",
    "obs:kindly:cpap.pulse_avg": "der Puls am Fingersensor",
    "obs:kindly:cpap.resp_rate": "die Atemfrequenz mit Maske",
    "obs:kindly:cpap.spo2_avg": "die Sauerstoffsättigung am Fingersensor",
    "obs:kindly:cpap.spo2_min": "die niedrigste Sauerstoffsättigung am Fingersensor",
    "obs:kindly:cpap.usage": "die Nutzungsdauer der CPAP-Maske",
    # energy
    "obs:kindly:energy.active": "der Energieverbrauch durch Bewegung",
    "obs:kindly:energy.hr_limit": "die eigene Pulsgrenze",
    "obs:kindly:energy.resting": "der Energieverbrauch in Ruhe",
    "obs:kindly:energy.total": "der gesamte Energieverbrauch",
    # glucose and laboratory
    "obs:kindly:glucose.max": "der höchste Glukosewert des Tages",
    "obs:kindly:glucose.mean": "der mittlere Glukosewert",
    "obs:kindly:glucose.min": "der niedrigste Glukosewert des Tages",
    "obs:kindly:glucose.target_high": "die obere Grenze des Glukose-Zielbereichs",
    "obs:kindly:glucose.target_low": "die untere Grenze des Glukose-Zielbereichs",
    "obs:kindly:lab.gfr_other": "die GFR",
    "obs:loinc:11054-4": "der LDL/HDL-Quotient",
    "obs:loinc:13457-7": "das LDL-Cholesterin",
    "obs:loinc:13978-2": "die Alpha-1-Globuline",
    "obs:loinc:13980-8": "das Albumin",
    "obs:loinc:13981-6": "die Alpha-2-Globuline",
    "obs:loinc:13982-4": "die Beta-Globuline",
    "obs:loinc:13983-2": "die Gamma-Globuline",
    "obs:loinc:1558-6": "die Nüchternglukose",
    "obs:loinc:1742-6": "der GPT-Wert",
    "obs:loinc:1920-8": "der GOT-Wert",
    "obs:loinc:1988-5": "der CRP-Wert",
    "obs:loinc:2085-9": "das HDL-Cholesterin",
    "obs:loinc:2089-1": "das LDL-Cholesterin",
    "obs:loinc:2093-3": "das Gesamtcholesterin",
    "obs:loinc:2132-9": "das Vitamin B12",
    "obs:loinc:2160-0": "das Kreatinin",
    "obs:loinc:2276-4": "das Ferritin",
    "obs:loinc:2324-2": "die Gamma-GT",
    "obs:loinc:2339-0": "der Blutzucker",
    "obs:loinc:2345-7": "die Glukose",
    "obs:loinc:2498-4": "das Eisen",
    "obs:loinc:2571-8": "die Triglyceride",
    "obs:loinc:2823-3": "das Kalium",
    "obs:loinc:2885-2": "das Gesamteiweiß",
    "obs:loinc:2951-2": "das Natrium",
    "obs:loinc:3016-3": "der TSH-Wert",
    "obs:loinc:3084-1": "die Harnsäure",
    "obs:loinc:43396-1": "das Non-HDL-Cholesterin",
    "obs:loinc:4548-4": "der HbA1c-Wert",
    "obs:loinc:62238-1": "die eGFR",
    "obs:loinc:62292-8": "das Vitamin D",
    "obs:loinc:6690-2": "die Zahl der Leukozyten",
    "obs:loinc:6768-6": "die alkalische Phosphatase",
    "obs:loinc:718-7": "das Hämoglobin",
    "obs:loinc:777-3": "die Zahl der Thrombozyten",
    # heart, breathing, oxygen
    "obs:kindly:hr.day_max": "der höchste Puls des Tages",
    "obs:kindly:hr.day_min": "der niedrigste Puls des Tages",
    "obs:kindly:hrv.night_5min_high": "der höchste 5-Minuten-Wert der HRV",
    "obs:kindly:hrv.night_rmssd": "die HRV",
    "obs:kindly:hrv.weekly_avg": "das 7-Nächte-Mittel der HRV",
    "obs:loinc:40443-4": "der Ruhepuls",
    "obs:loinc:8462-4": "der diastolische Blutdruck",
    "obs:loinc:8480-6": "der systolische Blutdruck",
    "obs:kindly:respiration.avg": "die Atemfrequenz",
    "obs:kindly:respiration.max": "die höchste Atemfrequenz des Tages",
    "obs:kindly:respiration.min": "die niedrigste Atemfrequenz des Tages",
    "obs:kindly:spo2.avg": "die Sauerstoffsättigung",
    "obs:kindly:spo2.min": "die niedrigste Sauerstoffsättigung des Tages",
    "obs:kindly:vo2max": "die Ausdauerfitness",
    # drinking and eating
    "obs:kindly:hydration.intake": "die Trinkmenge",
    "obs:kindly:nutrition.carbs": "die Menge an Kohlenhydraten",
    "obs:kindly:nutrition.energy": "die Energieaufnahme",
    "obs:kindly:nutrition.fat": "die Menge an Fett",
    "obs:kindly:nutrition.fibre": "die Menge an Ballaststoffen",
    "obs:kindly:nutrition.protein": "die Menge an Eiweiß",
    "obs:kindly:nutrition.salt": "die Menge an Salz",
    "obs:kindly:nutrition.sugar": "die Menge an Zucker",
    # headache
    "obs:kindly:headache.attacks": "die Zahl der Kopfschmerz-Attacken",
    "obs:kindly:headache.hours": "die Dauer der Kopfschmerzen",
    "obs:kindly:headache.strength": "der Höchstwert der Kopfschmerzen am Tag",
    # acute complaints
    "obs:kindly:illness.chest": "die Beschwerden an Brust und Lunge",
    "obs:kindly:illness.general": "die allgemeinen Beschwerden",
    "obs:kindly:illness.nose_throat": "die Beschwerden an Nase und Hals",
    "obs:kindly:illness.stomach": "die Beschwerden an Magen und Darm",
    # medications
    "obs:kindly:med.effect_strength": "die Nebenwirkungen",
    "obs:kindly:med.taken": "der Anteil der wie geplant genommenen Medikamente",
    # men's health
    "obs:kindly:men.desire": "die Lust auf Sex",
    "obs:kindly:men.energy": "die Tagesenergie",
    "obs:kindly:men.erection": "die Erektion",
    "obs:kindly:men.nocturia": "die Zahl der nächtlichen Toilettengänge",
    # wellbeing
    "obs:kindly:mind.activities_done": "die Zahl der erledigten Aktivitäten",
    "obs:kindly:mind.activities_planned": "die Zahl der geplanten Aktivitäten",
    "obs:kindly:mind.day": "die Bewertung des Tages",
    "obs:kindly:mind.energy": "die Energie",
    "obs:kindly:mind.restless": "die Unruhe",
    "obs:kindly:mind.mastery": "das Erfolgsgefühl bei Aktivitäten",
    "obs:kindly:mind.mood": "die Stimmung",
    "obs:kindly:mind.pleasure": "die Freude bei Aktivitäten",
    "obs:kindly:mind.rested": "das Gefühl, erholt aufgewacht zu sein",
    "obs:kindly:mind.skill_help": "die Hilfe durch Skills",
    "obs:kindly:mind.skills_used": "die Zahl der genutzten Skills",
    "obs:kindly:mind.stress": "der erlebte Stress",
    "obs:kindly:mind.stress_day": "der Stress am Tag",
    "obs:kindly:mind.tension": "die Anspannung",
    "obs:kindly:mind.tension_max": "der Höchstwert der Anspannung am Tag",
    "obs:kindly:mind.urge_selfharm": "der Drang, sich selbst zu schaden",
    "obs:kindly:mind.urge_substance": "der Drang zu Alkohol oder Drogen",
    "obs:kindly:mind.urge_suicide": "die Gedanken, nicht mehr leben zu wollen",
    # Polar
    "obs:kindly:polar.ans_charge": "die Erholung des Nervensystems",
    "obs:kindly:polar.cardio_load": "die Trainingsbelastung des Tages",
    "obs:kindly:polar.continuity": "die Ungestörtheit des Schlafs",
    "obs:kindly:polar.load_ratio": "die Belastung im Verhältnis zur Belastbarkeit",
    "obs:kindly:polar.recharge_status": "die nächtliche Erholung",
    "obs:kindly:polar.sleep_charge": "die Erholung im Schlaf",
    "obs:kindly:polar.sleep_score": "die Schlafbewertung",
    "obs:kindly:polar.strain": "die Belastung der letzten Tage",
    "obs:kindly:polar.tolerance": "die Belastbarkeit",
    "obs:kindly:polar.training_load": "die Belastung des Trainings",
    # questionnaires
    "obs:kindly:q.asrs": "der ASRS-Wert",
    "obs:kindly:q.epds": "der EPDS-Wert",
    "obs:kindly:q.gad7": "der GAD-7-Wert",
    "obs:kindly:q.hit6": "der HIT-6-Wert",
    "obs:kindly:q.midas": "der MIDAS-Wert",
    "obs:kindly:q.mrs": "der MRS-Wert",
    "obs:kindly:q.mrs_psychological": "der seelische Teil des MRS",
    "obs:kindly:q.mrs_somatic": "der körperliche Teil des MRS",
    "obs:kindly:q.mrs_urogenital": "der urogenitale Teil des MRS",
    "obs:kindly:q.phq9": "der PHQ-9-Wert",
    "obs:kindly:q.selfharm_item": "der Fragebogenwert zu Gedanken an Selbstverletzung",
    # shifts
    "obs:kindly:shift.kind": "die Schicht",
    # skinfolds
    "obs:kindly:skinfold.abdomen": "die Hautfalte am Bauch",
    "obs:kindly:skinfold.chest": "die Hautfalte an der Brust",
    "obs:kindly:skinfold.midaxillary": "die Hautfalte an der Achsel",
    "obs:kindly:skinfold.subscapular": "die Hautfalte am Schulterblatt",
    "obs:kindly:skinfold.suprailiac": "die Hautfalte an der Hüfte",
    "obs:kindly:skinfold.thigh": "die Hautfalte am Oberschenkel",
    "obs:kindly:skinfold.triceps": "die Hautfalte am Trizeps",
    # sleep
    "obs:loinc:93832-4": "die Schlafdauer",
    "obs:kindly:sleep.awake": "die nächtliche Wachzeit",
    "obs:kindly:sleep.awake_count": "die Zahl der nächtlichen Aufwachphasen",
    "obs:kindly:sleep.cycles": "die Zahl der Schlafzyklen",
    "obs:kindly:sleep.deep": "der Tiefschlaf",
    "obs:kindly:sleep.hr_avg": "der Puls im Schlaf",
    "obs:kindly:sleep.light": "der Leichtschlaf",
    "obs:kindly:sleep.nap": "die Zeit für Nickerchen",
    "obs:kindly:sleep.need": "der Schlafbedarf",
    "obs:kindly:sleep.need_baseline": "der übliche Schlafbedarf",
    "obs:kindly:sleep.rem": "der REM-Schlaf",
    "obs:kindly:sleep.respiration_avg": "die Atemfrequenz im Schlaf",
    "obs:kindly:sleep.score": "die Schlafbewertung",
    "obs:kindly:sleep.spo2_avg": "die Sauerstoffsättigung im Schlaf",
    "obs:kindly:sleep.spo2_min": "die niedrigste Sauerstoffsättigung im Schlaf",
    "obs:kindly:sleep.stress": "die Stressreaktion im Schlaf",
    "obs:kindly:sleepdiary.asleep": "die geschlafene Zeit",
    "obs:kindly:sleepdiary.awake": "die nächtliche Wachzeit laut Schlaftagebuch",
    "obs:kindly:sleepdiary.efficiency": "die Schlafeffizienz",
    "obs:kindly:sleepdiary.in_bed": "die Zeit im Bett",
    "obs:kindly:sleepdiary.latency": "die Einschlafdauer",
    "obs:kindly:sleepdiary.quality": "die Schlafqualität",
    # muscle soreness
    "obs:kindly:soreness.abs": "der Muskelkater am Bauch",
    "obs:kindly:soreness.biceps": "der Muskelkater im Bizeps",
    "obs:kindly:soreness.calves": "der Muskelkater in den Waden",
    "obs:kindly:soreness.chest": "der Muskelkater an der Brust",
    "obs:kindly:soreness.forearms": "der Muskelkater in den Unterarmen",
    "obs:kindly:soreness.glutes": "der Muskelkater am Po",
    "obs:kindly:soreness.hamstrings": "der Muskelkater an der Oberschenkelrückseite",
    "obs:kindly:soreness.lower_back": "der Muskelkater im unteren Rücken",
    "obs:kindly:soreness.max": "der Höchstwert des Muskelkaters",
    "obs:kindly:soreness.quads": "der Muskelkater an der Oberschenkelvorderseite",
    "obs:kindly:soreness.shoulders": "der Muskelkater in den Schultern",
    "obs:kindly:soreness.traps": "der Muskelkater im Nacken",
    "obs:kindly:soreness.triceps": "der Muskelkater im Trizeps",
    "obs:kindly:soreness.upper_back": "der Muskelkater im oberen Rücken",
    # stress (Garmin)
    "obs:kindly:stress.activity_minutes": "die Zeit in Bewegung",
    "obs:kindly:stress.avg": "die Stressreaktion des Körpers",
    "obs:kindly:stress.high_minutes": "die Zeit mit starker Stressreaktion",
    "obs:kindly:stress.low_minutes": "die Zeit mit leichter Stressreaktion",
    "obs:kindly:stress.max": "der Höchstwert der Stressreaktion am Tag",
    "obs:kindly:stress.medium_minutes": "die Zeit mit mittlerer Stressreaktion",
    "obs:kindly:stress.rest_minutes": "die Zeit in Ruhe",
    # training
    "obs:kindly:training.aerobic_te": "die Wirkung auf die Ausdauer",
    "obs:kindly:training.anaerobic_te": "die Wirkung auf Kraft und Tempo",
    "obs:kindly:training.avg_hr": "der Durchschnittspuls im Training",
    "obs:kindly:training.distance": "die Strecke im Training",
    "obs:kindly:training.duration": "die Trainingsdauer",
    "obs:kindly:training.elevation_gain": "die Höhenmeter im Training",
    "obs:kindly:training.energy": "der Energieverbrauch im Training",
    "obs:kindly:training.feel": "die gefühlte Bereitschaft für Bewegung",
    "obs:kindly:training.hr_zone1": "die Zeit in Pulszone 1",
    "obs:kindly:training.hr_zone2": "die Zeit in Pulszone 2",
    "obs:kindly:training.hr_zone3": "die Zeit in Pulszone 3",
    "obs:kindly:training.hr_zone4": "die Zeit in Pulszone 4",
    "obs:kindly:training.hr_zone5": "die Zeit in Pulszone 5",
    "obs:kindly:training.load": "die Belastung des Trainings",
    "obs:kindly:training.max_hr": "der Höchstpuls im Training",
    "obs:kindly:training.sets": "die Zahl der Sätze im Krafttraining",
    "obs:kindly:training.volume": "das Trainingsvolumen",
    # weather
    "obs:kindly:weather.clouds": "die Bewölkung",
    "obs:kindly:weather.daylight": "die Tageslänge",
    "obs:kindly:weather.humidity": "die Luftfeuchtigkeit",
    "obs:kindly:weather.precipitation": "der Niederschlag",
    "obs:kindly:weather.pressure": "der Luftdruck",
    "obs:kindly:weather.pressure_change": "die Änderung des Luftdrucks zum Vortag",
    "obs:kindly:weather.radiation": "die Lichtmenge",
    "obs:kindly:weather.sunrise": "der Sonnenaufgang",
    "obs:kindly:weather.sunset": "der Sonnenuntergang",
    "obs:kindly:weather.sunshine": "die Sonnenscheindauer",
    "obs:kindly:weather.temp_max": "die Höchsttemperatur",
    "obs:kindly:weather.temp_mean": "die Durchschnittstemperatur",
    "obs:kindly:weather.temp_min": "die Tiefsttemperatur",
    "obs:kindly:weather.uv": "der UV-Index",
    "obs:kindly:weather.wind": "die stärkste Windböe",
    # women's health
    "obs:kindly:women.bbt": "die Basaltemperatur",
    "obs:kindly:women.bleeding": "die Blutung",
    "obs:kindly:women.cramps": "die Unterleibsschmerzen",
    "obs:kindly:women.hot_flush_bother": "die Belastung durch Hitzewallungen",
    "obs:kindly:women.hot_flush_severity": "die Stärke der stärksten Hitzewallung",
    "obs:kindly:women.hot_flushes": "die Zahl der Hitzewallungen",
    "obs:kindly:women.night_sweats": "der Nachtschweiß",
}
# subjects in the plural ("die Beschwerden …", "die Triglyceride"): the verb follows
PLURAL = {
    code
    for code, s in SUBJECT.items()
    if s.startswith(("die Beschwerden", "die allgemeinen Beschwerden", "die Magen-", "die Nebenwirkungen", "die Triglyceride", "die Unterleibsschmerzen",
                     "die Alpha-", "die Beta-Globuline", "die Gamma-Globuline", "die Gedanken", "die Höhenmeter"))
}  # fmt: skip
# yes or no on a day: (when it was yes, for the numbers' sentence; the day as an event, for several values at once)
YES_NO = {
    "derived:training_day": ("an Trainingstagen", "ein Trainingstag"),
    "obs:kindly:illness.sick": ("an Krankheitstagen", "ein Krankheitstag"),
    "obs:kindly:headache.acute": ("an Tagen mit einem Akutmittel gegen Kopfschmerz", "ein Tag mit Akutmittel"),
    "obs:kindly:smoking.stop": ("nach dem Rauchstopp", "ein Tag nach dem Rauchstopp"),
    "obs:kindly:mind.selfharm": ("an Tagen mit Selbstverletzung", "ein Tag mit Selbstverletzung"),
    "obs:kindly:women.lh": ("an Tagen mit positivem Ovulationstest", "ein positiver Ovulationstest"),
}
# how strong something was felt: "stärker" and "schwächer", not "höher" (complaints, pain, urges, soreness)
STRENGTH = (
    "obs:kindly:body.pain_interference", "obs:kindly:body.headache", "obs:kindly:body.stomach",
    "obs:kindly:illness.", "obs:kindly:soreness.abs", "obs:kindly:soreness.biceps", "obs:kindly:soreness.calves",
    "obs:kindly:soreness.chest", "obs:kindly:soreness.forearms", "obs:kindly:soreness.glutes",
    "obs:kindly:soreness.hamstrings", "obs:kindly:soreness.lower_back", "obs:kindly:soreness.quads",
    "obs:kindly:soreness.shoulders", "obs:kindly:soreness.traps", "obs:kindly:soreness.triceps",
    "obs:kindly:soreness.upper_back", "obs:kindly:mind.urge_",
    "obs:kindly:mind.stress", "obs:kindly:smoking.craving", "obs:kindly:women.cramps", "obs:kindly:women.hot_flush_bother",
    "obs:kindly:women.night_sweats", "obs:kindly:women.bleeding", "obs:kindly:med.effect_strength",
    "obs:kindly:mind.tension", "obs:kindly:body.pain",
    "obs:kindly:men.desire", "derived:stress_awake", "obs:kindly:stress.avg",
    "obs:kindly:sleep.stress",
)  # fmt: skip

# Written by hand where the rule reads badly (request, 2026-12-12: the four parts of a sentence, "if up", "if down",
# "then up", "then down". "{when}" is where the sentence says when ("in der Nacht darauf").
OVERRIDE = {
    "derived:training_day": (
        "an dem Tag trainiert wurde", "an dem Tag nicht trainiert wurde",
        "wurde {when} öfter trainiert", "wurde {when} seltener trainiert",
    ),
    "obs:kindly:illness.sick": (
        "der Tag ein Krankheitstag war", "der Tag kein Krankheitstag war",
        "war {when} öfter ein Krankheitstag", "war {when} seltener ein Krankheitstag",
    ),
    "obs:kindly:headache.acute": (
        "ein Akutmittel gegen Kopfschmerz genommen wurde", "kein Akutmittel gegen Kopfschmerz genommen wurde",
        "wurde {when} öfter ein Akutmittel gegen Kopfschmerz genommen",
        "wurde {when} seltener ein Akutmittel gegen Kopfschmerz genommen",
    ),
    "obs:kindly:smoking.stop": (
        "der Rauchstopp schon begonnen hatte", "der Rauchstopp noch nicht begonnen hatte",
        "lag {when} öfter schon nach dem Rauchstopp", "lag {when} öfter noch vor dem Rauchstopp",
    ),
    "obs:kindly:mind.selfharm": (
        "es zu Selbstverletzung kam", "es nicht zu Selbstverletzung kam",
        "kam es {when} öfter zu Selbstverletzung", "kam es {when} seltener zu Selbstverletzung",
    ),
    "obs:kindly:women.lh": (
        "der Ovulationstest positiv war", "der Ovulationstest negativ war",
        "war der Ovulationstest {when} öfter positiv", "war der Ovulationstest {when} öfter negativ",
    ),
    "derived:sleep_onset": (
        "später eingeschlafen wurde als sonst", "früher eingeschlafen wurde als sonst",
        "wurde {when} öfter später eingeschlafen als sonst", "wurde {when} öfter früher eingeschlafen als sonst",
    ),
    "derived:sleep_wake": (
        "später aufgewacht wurde als sonst", "früher aufgewacht wurde als sonst",
        "wurde {when} öfter später aufgewacht als sonst", "wurde {when} öfter früher aufgewacht als sonst",
    ),
    "obs:kindly:weather.sunrise": (
        "die Sonne später aufging als sonst", "die Sonne früher aufging als sonst",
        "ging die Sonne {when} öfter später auf als sonst", "ging die Sonne {when} öfter früher auf als sonst",
    ),
    "obs:kindly:weather.sunset": (
        "die Sonne später unterging als sonst", "die Sonne früher unterging als sonst",
        "ging die Sonne {when} öfter später unter als sonst", "ging die Sonne {when} öfter früher unter als sonst",
    ),
    "obs:kindly:weather.pressure_change": (
        "der Luftdruck stärker stieg als sonst", "der Luftdruck stärker fiel als sonst",
        "stieg der Luftdruck {when} öfter stärker als sonst", "fiel der Luftdruck {when} öfter stärker als sonst",
    ),
    "obs:kindly:shift.kind": (
        "die Schicht später lag als sonst", "die Schicht früher lag als sonst",
        "lag die Schicht {when} öfter später als sonst", "lag die Schicht {when} öfter früher als sonst",
    ),
    "obs:kindly:mind.rested": (
        "erholter aufgewacht wurde als sonst", "weniger erholt aufgewacht wurde als sonst",
        "wurde {when} öfter erholter aufgewacht als sonst", "wurde {when} öfter weniger erholt aufgewacht als sonst",
    ),
    "obs:loinc:41950-7": (
        "mehr Schritte gegangen wurden als sonst", "weniger Schritte gegangen wurden als sonst",
        "wurden {when} öfter mehr Schritte gegangen als sonst", "wurden {when} öfter weniger Schritte gegangen als sonst",
    ),
    "obs:kindly:activity.floors": (
        "mehr Stockwerke hochgestiegen wurden als sonst", "weniger Stockwerke hochgestiegen wurden als sonst",
        "wurden {when} öfter mehr Stockwerke hochgestiegen als sonst",
        "wurden {when} öfter weniger Stockwerke hochgestiegen als sonst",
    ),
    "obs:kindly:alcohol.drinks": (
        "mehr Alkohol getrunken wurde als sonst", "weniger Alkohol getrunken wurde als sonst",
        "wurde {when} öfter mehr Alkohol getrunken als sonst", "wurde {when} öfter weniger Alkohol getrunken als sonst",
    ),
    "obs:kindly:smoking.cigarettes": (
        "mehr Zigaretten geraucht wurden als sonst", "weniger Zigaretten geraucht wurden als sonst",
        "wurden {when} öfter mehr Zigaretten geraucht als sonst",
        "wurden {when} öfter weniger Zigaretten geraucht als sonst",
    ),
    "obs:kindly:hydration.intake": (
        "mehr getrunken wurde als sonst", "weniger getrunken wurde als sonst",
        "wurde {when} öfter mehr getrunken als sonst", "wurde {when} öfter weniger getrunken als sonst",
    ),
    "obs:kindly:headache.attacks": (
        "es mehr Kopfschmerz-Attacken gab als sonst", "es weniger Kopfschmerz-Attacken gab als sonst",
        "gab es {when} öfter mehr Kopfschmerz-Attacken als sonst",
        "gab es {when} öfter weniger Kopfschmerz-Attacken als sonst",
    ),
    "obs:kindly:women.hot_flushes": (
        "es mehr Hitzewallungen gab als sonst", "es weniger Hitzewallungen gab als sonst",
        "gab es {when} öfter mehr Hitzewallungen als sonst", "gab es {when} öfter weniger Hitzewallungen als sonst",
    ),
    "obs:kindly:sleep.awake_count": (
        "es mehr nächtliche Aufwachphasen gab als sonst", "es weniger nächtliche Aufwachphasen gab als sonst",
        "gab es {when} öfter mehr nächtliche Aufwachphasen als sonst",
        "gab es {when} öfter weniger nächtliche Aufwachphasen als sonst",
    ),
    "obs:kindly:men.nocturia": (
        "es mehr nächtliche Toilettengänge gab als sonst", "es weniger nächtliche Toilettengänge gab als sonst",
        "gab es {when} öfter mehr nächtliche Toilettengänge als sonst",
        "gab es {when} öfter weniger nächtliche Toilettengänge als sonst",
    ),
    "obs:kindly:tasks.done": (
        "mehr Aufgaben erledigt wurden als sonst", "weniger Aufgaben erledigt wurden als sonst",
        "wurden {when} öfter mehr Aufgaben erledigt als sonst", "wurden {when} öfter weniger Aufgaben erledigt als sonst",
    ),
    "obs:kindly:calendar.count": (
        "es mehr Termine gab als sonst", "es weniger Termine gab als sonst",
        "gab es {when} öfter mehr Termine als sonst", "gab es {when} öfter weniger Termine als sonst",
    ),
    "obs:kindly:habits.kept": (
        "mehr Gewohnheiten eingehalten wurden als sonst", "weniger Gewohnheiten eingehalten wurden als sonst",
        "wurden {when} öfter mehr Gewohnheiten eingehalten als sonst",
        "wurden {when} öfter weniger Gewohnheiten eingehalten als sonst",
    ),
    "obs:kindly:mind.activities_done": (
        "mehr Aktivitäten erledigt wurden als sonst", "weniger Aktivitäten erledigt wurden als sonst",
        "wurden {when} öfter mehr Aktivitäten erledigt als sonst",
        "wurden {when} öfter weniger Aktivitäten erledigt als sonst",
    ),
    "obs:kindly:mind.skills_used": (
        "mehr Skills genutzt wurden als sonst", "weniger Skills genutzt wurden als sonst",
        "wurden {when} öfter mehr Skills genutzt als sonst", "wurden {when} öfter weniger Skills genutzt als sonst",
    ),
    "obs:kindly:training.sets": (
        "mehr Sätze trainiert wurden als sonst", "weniger Sätze trainiert wurden als sonst",
        "wurden {when} öfter mehr Sätze trainiert als sonst", "wurden {when} öfter weniger Sätze trainiert als sonst",
    ),
    "obs:kindly:men.erection": (
        "die Erektion besser war als sonst", "die Erektion schlechter war als sonst",
        "war die Erektion {when} öfter besser als sonst", "war die Erektion {when} öfter schlechter als sonst",
    ),
    "obs:kindly:sleep.nap": (
        "länger tagsüber geschlafen wurde als sonst", "kürzer tagsüber geschlafen wurde als sonst",
        "wurde {when} öfter länger tagsüber geschlafen als sonst",
        "wurde {when} öfter kürzer tagsüber geschlafen als sonst",
    ),
}  # fmt: skip
# values with their own words for the direction
DIRECTION = {
    **dict.fromkeys(
        ("obs:kindly:activity.distance", "obs:kindly:training.distance"), ("länger", "kürzer")
    ),
    **dict.fromkeys(
        ("obs:kindly:sleep.need", "obs:kindly:sleep.need_baseline", "obs:kindly:body.hip", "obs:kindly:body.neck",
         "obs:loinc:8280-0", "obs:kindly:weather.radiation", "obs:kindly:cpap.leak95", "obs:kindly:cpap.leak_median",
         "derived:sleep_irregularity_7d", "derived:energy_burn_gap", "obs:kindly:body_battery.drained",
         "obs:kindly:training.body_battery_change", "obs:kindly:mind.skill_help"),
        ("größer", "kleiner"),
    ),
    **dict.fromkeys(
        ("obs:kindly:weather.clouds", "obs:kindly:weather.precipitation", "obs:kindly:weather.wind",
         "obs:kindly:body_battery.charged", "obs:kindly:training.aerobic_te", "obs:kindly:training.anaerobic_te"),
        ("stärker", "schwächer"),
    ),
    "obs:kindly:weather.daylight": ("länger", "kürzer"),
}  # fmt: skip
# the pairs of words of a value's direction
PAIRS = {"länger": ("länger", "kürzer"), "kürzer": ("länger", "kürzer"), "später": ("später", "früher"),
         "früher": ("später", "früher")}  # fmt: skip


def active() -> bool:
    return (get_language() or "").startswith("de")


def subject(code: str, fallback: str) -> str:
    """A value without words of its own (a building block defined later, ADR-0143): "der Wert „…“"."""
    return SUBJECT.get(code) or (f"der Wert „{fallback}“" if fallback else "der Wert")


def directions(code: str, word: str = "") -> tuple[str, str]:
    """(up, down) of a value: stärker/schwächer for what is felt, länger/kürzer for durations, später/früher for times
    of day, else höher/niedriger (counts are said as "die Zahl der …")."""
    if code in DIRECTION:
        return DIRECTION[code]
    if code.startswith(STRENGTH) and code not in ("obs:kindly:body.pain_max", "obs:kindly:mind.tension_max"):
        return "stärker", "schwächer"
    return PAIRS.get(word, ("höher", "niedriger"))


def clauses(code: str, word: str = "", fallback: str = "") -> tuple[str, str, str, str]:
    """The four parts of a sentence for one value: (if up, if down, then up, then down)."""
    if code in OVERRIDE:
        return OVERRIDE[code]
    name = subject(code, fallback)
    name = f"{name}," if "," in name else name  # "der Drang, sich selbst zu schaden, stärker"
    verb = "waren" if code in PLURAL else "war"
    up, down = directions(code, word)
    return (
        f"{name} {up} {verb} als sonst",
        f"{name} {down} {verb} als sonst",
        f"{verb} {name} {{when}} öfter {up} als sonst",
        f"{verb} {name} {{when}} öfter {down} als sonst",
    )


def _plural(codes) -> bool:
    return len(codes) > 1 or any(c in PLURAL for c in codes)


def _names(codes, fallbacks) -> str:
    names = [subject(c, f) for c, f in zip(codes, fallbacks, strict=False)]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " und " + names[-1]


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def _bold(clause: str, code: str) -> str:
    """The value's own words in bold, as on the pages before; the rest plain."""
    name = SUBJECT.get(code)
    if not name or name not in clause:
        return format_html("{}", clause)
    before, after = clause.split(name, 1)
    return format_html("{}<strong>{}</strong>{}", before, name, after)


def sentence(f: dict) -> str | None:
    """The finding's first sentence in German: "Wenn [if-part of A], [then-part of B]: an etwa 68 von 100 solchen
    Tagen." None in another language (the template's sentence stands)."""
    if not active() or "first_code" not in f or "second_code" not in f:
        return None
    firsts, seconds = f.get("first_codes") or [f["first_code"]], f.get("second_codes") or [f["second_code"]]
    first_names = f.get("firsts") or [f.get("first_one", f.get("first", ""))]
    second_names = f.get("seconds") or [f.get("second_one", f.get("second", ""))]
    tail = format_html(": an etwa {} von 100 solchen Tagen.", f["share"])
    up = f["effect"] > 0
    if len(firsts) == 1:
        condition = _bold(clauses(firsts[0], f["first_word"], first_names[0])[0], firsts[0])
    else:  # values that move in step, named together
        verb = "waren" if _plural(firsts) else "war"
        a_up, _a_down = directions(firsts[0], f["first_word"])
        condition = format_html("<strong>{}</strong> {} {} als sonst", _names(firsts, first_names), a_up, verb)
    if len(seconds) == 1:
        parts = clauses(seconds[0], f["second_word"], second_names[0])
        result = _bold((parts[2] if up else parts[3]).replace("{when}", f["when"]), seconds[0])
    else:
        verb = "waren" if _plural(seconds) else "war"
        b_up, b_down = directions(seconds[0], f["second_word"])
        result = format_html(
            "{} <strong>{}</strong> {} öfter {} als sonst", verb, _names(seconds, second_names), f["when"],
            b_up if up else b_down,
        )  # fmt: skip
    return format_html("Wenn {}, {}{}", condition, result, tail)


def also(code: str, fallback: str, direction: str) -> str | None:
    """ "Die Schlafbewertung war dabei ebenfalls niedriger." for a score that follows a finding."""
    if not active():
        return None
    verb = "waren" if code in PLURAL else "war"
    up, down = directions(code, direction)
    lower = direction in ("niedriger", "kürzer", "früher", "weniger", "seltener", "schwächer")
    return format_html("{} {} dabei ebenfalls {}.", _cap(subject(code, fallback)), verb, down if lower else up)


def numbers(f: dict, high: str, low: str, unit: str) -> str | None:
    """ "Die HRV lag im Schnitt bei 35 ms, wenn der Anteil … hoch war, und bei 42 ms, wenn er niedrig war." """
    if not active() or "first_code" not in f or "second_code" not in f:
        return None
    first, second = f["first_code"], f["second_code"]
    y = _cap(subject(second, f.get("second_one", f.get("second", ""))))
    lay = "lagen" if second in PLURAL else "lag"
    value = lambda v: f"{v} {unit}".strip()  # noqa: E731
    if first in YES_NO:
        return format_html(
            "{} {} im Schnitt bei <strong>{}</strong> {}, an den übrigen Tagen bei {}.",
            y, lay, value(high), YES_NO[first][0], value(low),
        )  # fmt: skip
    x = subject(first, f.get("first_one", f.get("first", "")))
    was = "waren" if first in PLURAL else "war"
    return format_html(
        "{} {} im Schnitt bei <strong>{}</strong>, wenn {} hoch {}, und bei {}, wenn der Wert niedrig war.",
        y, lay, value(high), x, was, value(low),
    )  # fmt: skip


def table(features: dict) -> str:
    """Every value with its four parts, for reading through (docs/zusammenhaenge-texte.md)."""
    from .present import words

    rows = [
        "# Satzteile der Zusammenhänge",
        "",
        "Erzeugt mit `python manage.py wording_table` aus `src/analysis/wording.py` (ADR-0168). Ein Satz lautet:",
        "„Wenn [Wenn-Teil des einen Werts], [Folge-Teil des anderen Werts]: an etwa 68 von 100 solchen Tagen.“",
        "„{when}“ steht für die Zeit, etwa „in der Nacht darauf“. Von Hand geschrieben: ✎.",
        "",
        "| Wert | Wenn höher | Wenn niedriger | Folge höher | Folge niedriger |",
        "|---|---|---|---|---|",
    ]
    for code in sorted(features):
        if code.startswith("obs:kindly:def."):
            continue
        feature = features[code]
        word = str(words(feature, code)["more"])
        parts = clauses(code, word, str(feature.name))
        mark = " ✎" if code in OVERRIDE else ""
        rows.append(f"| `{code}`{mark} | " + " | ".join(parts) + " |")
    return "\n".join(rows) + "\n"


__all__ = ["OVERRIDE", "SUBJECT", "YES_NO", "also", "clauses", "mark_safe", "numbers", "sentence", "subject", "table"]

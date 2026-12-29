# Synthetic personas, one per target group (docs/auftrag-zielgruppen-2026-12-08.md, Abnahme): accounts with a
# few months of invented values, for checks and the pictures of the public pages. Never real data.
# Run in the development stack:  docker compose exec -T web python manage.py shell < ci/personas/setup.py
import math
import random
from datetime import datetime, time, timedelta
from types import SimpleNamespace

from allauth.account.models import EmailAddress
from django.utils import timezone

from accounts.legal import CONSENT_VERSION
from accounts.models import User
from core.rls import ensure_subject, subject_context
from health.own import save
from modules import registry, service  # noqa: F401 - registry: the packages

PW = "Synthetic-Persona-2026!"
import os

RESET = os.environ.get("PERSONA_RESET") == "1"
DAYS = 100
today = timezone.localdate()


def persona(key, first_name, packages, series, view_mode="simple"):
    email = f"persona-{key}@example.com"
    u = User.objects.filter(email=email).first() or User.objects.create_user(email=email, password=PW)
    u.set_password(PW)
    u.first_name = first_name
    u.view_mode = view_mode
    u.welcomed = True
    u.address_asked = True
    u.health_consent_version = CONSENT_VERSION
    u.save()
    EmailAddress.objects.update_or_create(user=u, email=email, defaults={"verified": True, "primary": True})
    ensure_subject(u.subject_id)
    for p in ["start", *packages]:
        service.add_package(u, p)
    req = SimpleNamespace(user=u)
    rng = random.Random(key)
    with subject_context(u.subject_id):
        from health.models import Observation

        if Observation.objects.filter(subject_id=u.subject_id).exists() and not RESET:
            return u  # running it again must not double the values
        if RESET:  # the personas' own entries anew (synthetic accounts only)
            from sources.models import RawRecord

            RawRecord.objects.filter(subject_id=u.subject_id, source="kindly").delete()
        for i in range(1, DAYS):
            moment = datetime.combine(today - timedelta(days=i), time(8))
            for area, values in series(i, rng).items():
                if not values:
                    continue
                if area == "women_day":  # as the menopause page saves it
                    from women.service import save_entry

                    save_entry(u.subject_id, moment.date(), values)
                elif area == "headache":  # as the headache diary saves it (Z3)
                    from headache.service import add_attack

                    add_attack(u.subject_id, moment.date(), values)
                elif area == "glucose":  # source data: written in the worker (ci/personas/glucose_worker.py)
                    continue
                elif area == "drinks_day":  # as the drinks page saves it (Z2)
                    from consumption.service import save_entry as save_drinks

                    save_drinks(u.subject_id, moment.date(), values, none=not any(values.values()))
                else:
                    save(req, area, values, moment, warn=False)
    return u


def cpap(i, rng):
    return {
        "sleep": {"loinc:93832-4": round(6.4 + rng.random(), 2)},
        "breathing": {
            "kindly:cpap.usage": 330 + rng.randint(-60, 60),
            "kindly:cpap.ahi": round(2 + rng.random() * 3 + (2 if i > 70 else 0), 1),
            "kindly:cpap.leak95": round(0.1 + rng.random() * 0.2, 2),
        },
    }


def menopause(i, rng):
    wave = 1 + math.sin(i / 9)
    return {
        "women_day": {
            "hot_flushes": max(0, round(2 + 2 * wave + rng.randint(-1, 1))),
            "night_sweats": min(3, max(0, round(wave + rng.random() - 0.3))),
        },
        "sleep": {"loinc:93832-4": round(6.2 + rng.random() - 0.2 * wave, 2)},
    }


def fitness(i, rng):
    return {
        "sleep": {"loinc:93832-4": round(7 + rng.random() * 0.8, 2)},
        "vitals": {"loinc:40443-4": 52 + rng.randint(-2, 2), "kindly:hrv.night_rmssd": 55 + rng.randint(-6, 6)},
        "activity": {"loinc:41950-7": 9000 + rng.randint(-3000, 4000)},
    }


def alcohol(i, rng):
    weekend = (today - timedelta(days=i)).weekday() >= 4
    return {
        **basic(i, rng),
        "drinks_day": {
            "beer": rng.randint(1, 3) if weekend else rng.choice((0, 0, 1)),
            "wine": rng.choice((0, 1)) if weekend else 0,
        },
    }


def basic(i, rng):
    return {
        "sleep": {"loinc:93832-4": round(6.6 + rng.random(), 2)},
        "vitals": {"loinc:40443-4": 60 + rng.randint(-3, 3), "kindly:hrv.night_rmssd": 35 + rng.randint(-5, 5)},
        "activity": {"loinc:41950-7": 6500 + rng.randint(-2500, 2500)},
    }


made = [
    persona("cpap", "Uwe", ["sleep"], cpap),
    persona("menopause", "Petra", ["menopause"], menopause),
    persona("fitness", "Jana", ["fitness"], fitness, view_mode="full"),
]
from core.modules import PACKAGES  # the topics added later get a persona as they come (Z2 to Z11)


def headache(i, rng):
    found = basic(i, rng)
    if i % 6 == 0 or rng.random() < 0.05:
        found["headache"] = {
            "strength": rng.randint(4, 8),
            "hours": rng.choice((3, 5, 8)),
            "kind": rng.choice(("migraine", "unsure")),
            "symptoms": ["light"],
            "med": "other",
            "effect": rng.randint(1, 3),
        }
    return found


def glucose(i, rng):
    found = basic(i, rng)
    if i <= 30:
        found["glucose"] = [
            [f"{h:02d}:{m:02d}", round(110 + 35 * math.sin((h - 7) / 3) * (h in range(7, 22)) + rng.randint(-15, 15))]
            for h in range(24)
            for m in (0, 15, 30, 45)
        ]
    return found


SERIES = {"alcohol": alcohol, "headache": headache, "glucose": glucose}
for key, name in (
    ("alcohol", "Tom"),
    ("headache", "Mira"),
    ("energy", "Lea"),
    ("adhd", "Noa"),
    ("smokefree", "Kai"),
    ("shiftwork", "Ali"),
    ("glucose", "Eva"),
):
    if key in PACKAGES:
        made.append(persona(key, name, [key], SERIES.get(key, basic)))
eva = next((u for u in made if u.email == "persona-glucose@example.com"), None)
if eva is not None:  # the own target range as the person or her diabetes team set it (synthetic)
    from glucose.service import save_target

    with subject_context(eva.subject_id):
        save_target(eva.subject_id, 70, 180)
print("personas", [u.email for u in made])


# Questionnaires behind KINDLY_LICENSED_QUESTIONNAIRES (ADR-0134): one result each, synthetic.
from django.conf import settings as conf

from questionnaires.service import history, submit

if conf.KINDLY_LICENSED_QUESTIONNAIRES:
    for email, key, answers in (
        ("persona-headache@example.com", "hit6", {"1": 11, "2": 10, "3": 13, "4": 10, "5": 8, "6": 10}),
        ("persona-headache@example.com", "midas", {"1": 2, "2": 4, "3": 3, "4": 2, "5": 1}),
        ("persona-adhd@example.com", "asrs", {"1": 3, "2": 2, "3": 3, "4": 4, "5": 1, "6": 2}),
    ):
        u = User.objects.filter(email=email).first()
        if u is None:
            continue
        service.apply(u, set(service.active(u)) | {"questionnaires"})
        with subject_context(u.subject_id):
            if RESET or not history(u.subject_id, key, limit=1):
                submit(u.subject_id, key, answers)

# Stage C (ADR-0135, behind KINDLY_TRAINING_ADAPT): Jana's coach suggested a plan kindly may adapt, 80-120 %;
# three weeks of sessions with "How was it?" and the weekly amounts. Synthetic.
if conf.KINDLY_TRAINING_ADAPT:
    from careplan import adapt as A
    from careplan.models import Task
    from careplan.service import build
    from sharing.context import email_hmac
    from sharing.models import Share

    coach = User.objects.filter(email="persona-coach@example.com").first() or User.objects.create_user(
        email="persona-coach@example.com", password=PW
    )
    coach.set_password(PW)
    coach.first_name = "Coach Tim"
    coach.account_type = "professional"
    coach.profession = "trainer"
    coach.review = "approved"
    coach.welcomed = True
    coach.address_asked = True
    coach.save()
    EmailAddress.objects.update_or_create(user=coach, email=coach.email, defaults={"verified": True, "primary": True})
    ensure_subject(coach.subject_id)
    jana = User.objects.get(email="persona-fitness@example.com")
    service.apply(jana, set(service.active(jana)) | {"plan"})
    with subject_context(jana.subject_id):
        share = Share.objects.filter(subject_id=jana.subject_id, grantee_id=coach.subject_id).first()
        if share is None:
            share = Share.objects.create(
                subject_id=jana.subject_id,
                grantee_id=coach.subject_id,
                grantee_hmac=email_hmac(coach.email),
                label="Coach Tim",
                role="doctor",
                domains=["training", "mind"],
                items=["values", "suggest_plan"],
                consent_version="share-consent/1",
            )
        if RESET:
            Task.objects.filter(subject_id=jana.subject_id, kind="training", origin="professional").delete()
        if not Task.objects.filter(subject_id=jana.subject_id, kind="training", origin="professional").exists():
            monday = today - timedelta(days=today.weekday())
            start = monday - timedelta(days=21)
            fields = {
                "kind": "training",
                "title": "Kraft zweimal pro Woche",
                "note": "",
                "times": ["17:00"],
                "weekdays": [0, 3],
                "start": start,
                "end": None,
                "spec": {
                    "exercises": [
                        {"name": "Kniebeuge", "sets": 3, "reps": 10, "weight_kg": 40.0},
                        {"name": "Rudern", "sets": 3, "reps": 12, "weight_kg": 25.0},
                    ],
                    "adapt": {"low": 80, "high": 120, "weeks": {}},
                },
            }
            task = build(jana.subject_id, fields, status="active", origin="professional", suggested_by=coach.subject_id)
            done, feedback, weeks = [], {}, {}
            for w, (effort, mood, level, why) in enumerate(
                ((5, 3, 100, ["start"]), (5, 3, 105, ["steady"]), (9, 1, 95, ["hard", "mood"]))
            ):
                week_monday = start + timedelta(days=7 * w)
                for d in (week_monday, week_monday + timedelta(days=3)):
                    done.append(d.isoformat())
                    feedback[d.isoformat()] = {"effort": effort, "mood": mood}
                weeks[A.week_key(week_monday)] = {"level": level, "why": why}
            task.done_days, task.feedback = done, feedback
            task.spec["adapt"]["weeks"] = weeks
            task.save()
    print("coach", coach.email, "share", share.pk)

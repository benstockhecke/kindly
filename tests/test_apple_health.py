"""
The Apple Health export as a file (ADR-0159): read as a stream, sources not added up, sleep on the day of waking
up, entities refused, and the whole way from the upload to the values. The export is synthetic.
"""

import io
import zipfile

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from conftest import app_page, db_role, login
from core.rls import subject_context
from sources import files
from sources.adapters import InvalidResponse
from sources.apple_health import mappers
from sources.apple_health.source import AppleHealthSource, pseudonym
from test_sources_ui import reauthenticate

HEAD = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE HealthData [
<!ELEMENT HealthData (ExportDate,Me,(Record|Correlation|Workout)*)>
<!ATTLIST HealthData locale CDATA #REQUIRED>
]>
<HealthData locale="de_DE">
 <ExportDate value="2026-12-10 20:00:00 +0100"/>
 <Me HKCharacteristicTypeIdentifierBiologicalSex="HKBiologicalSexNotSet"/>
"""
WATCH, PHONE = "Synthetic Person's Apple Watch", "Synthetic Person's iPhone"


def rec(kind, value, unit, start, end=None, source=WATCH):
    return (
        f' <Record type="{kind}" sourceName="{source}" unit="{unit}" value="{value}" '
        f'startDate="{start}" endDate="{end or start}"/>\n'
    )


SLEEP = "HKCategoryTypeIdentifierSleepAnalysis"
EXPORT = (
    HEAD
    + "".join(
        [
            rec("HKQuantityTypeIdentifierStepCount", 5000, "count", "2026-12-09 09:00:00 +0100"),
            rec("HKQuantityTypeIdentifierStepCount", 3000, "count", "2026-12-09 18:00:00 +0100"),
            rec("HKQuantityTypeIdentifierStepCount", 7500, "count", "2026-12-09 12:00:00 +0100", source=PHONE),
            rec("HKQuantityTypeIdentifierBodyMass", 176.4, "lb", "2026-12-09 07:00:00 +0100", source=PHONE),
            rec("HKQuantityTypeIdentifierBodyMass", 80.5, "kg", "2026-12-09 21:00:00 +0100", source=PHONE),
            rec("HKQuantityTypeIdentifierOxygenSaturation", 0.97, "%", "2026-12-09 03:00:00 +0100"),
            rec("HKQuantityTypeIdentifierOxygenSaturation", 0.95, "%", "2026-12-09 04:00:00 +0100"),
            ' <Correlation type="HKCorrelationTypeIdentifierBloodPressure" sourceName="Synthetic cuff" '
            'startDate="2026-12-09 08:00:00 +0100" endDate="2026-12-09 08:00:00 +0100">\n',
            rec(
                "HKQuantityTypeIdentifierBloodPressureSystolic",
                128,
                "mmHg",
                "2026-12-09 08:00:00 +0100",
                source="Synthetic cuff",
            ),
            rec(
                "HKQuantityTypeIdentifierBloodPressureDiastolic",
                82,
                "mmHg",
                "2026-12-09 08:00:00 +0100",
                source="Synthetic cuff",
            ),
            " </Correlation>\n",
            rec(
                "HKQuantityTypeIdentifierBloodPressureSystolic",
                128,
                "mmHg",
                "2026-12-09 08:00:00 +0100",
                source="Synthetic cuff",
            ),
            # a night from 23:00 to 07:00 belongs to the 10th; the iPhone saw only "in bed"
            rec(
                SLEEP,
                "HKCategoryValueSleepAnalysisAsleepCore",
                "",
                "2026-12-09 23:00:00 +0100",
                "2026-12-10 01:00:00 +0100",
            ),
            rec(
                SLEEP,
                "HKCategoryValueSleepAnalysisAsleepDeep",
                "",
                "2026-12-10 01:00:00 +0100",
                "2026-12-10 02:30:00 +0100",
            ),
            rec(
                SLEEP, "HKCategoryValueSleepAnalysisAwake", "", "2026-12-10 02:30:00 +0100", "2026-12-10 02:45:00 +0100"
            ),
            rec(
                SLEEP,
                "HKCategoryValueSleepAnalysisAsleepREM",
                "",
                "2026-12-10 02:45:00 +0100",
                "2026-12-10 07:00:00 +0100",
            ),
            rec(
                SLEEP,
                "HKCategoryValueSleepAnalysisInBed",
                "",
                "2026-12-09 22:30:00 +0100",
                "2026-12-10 07:10:00 +0100",
                source=PHONE,
            ),
            ' <Workout workoutActivityType="HKWorkoutActivityTypeRunning" duration="42.5" durationUnit="min" '
            'totalEnergyBurned="410" totalEnergyBurnedUnit="kcal" sourceName="' + WATCH + '" '
            'startDate="2026-12-09 17:00:00 +0100" endDate="2026-12-09 17:42:30 +0100"/>\n',
        ]
    )
    + "</HealthData>\n"
)


def zipped(text: str, name="apple_health_export/export.xml") -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(name, text)
        z.writestr("apple_health_export/export_cda.xml", "<ClinicalDocument/>")
    return out.getvalue()


def imported(text=EXPORT):
    return AppleHealthSource().import_archive(files.Archive(io.BytesIO(zipped(text))), "Europe/Berlin")


def _observations(result):
    return {o.concept: o.value for o in result.observations}


def test_the_export_becomes_days_without_adding_up_the_sources():
    found = imported()
    assert found.account_id == "apple-health" and found.files == {}  # the export itself is not kept
    activity = {r.key: r.payload for r in found.records["activity"]}
    steps = activity["2026-12-09"]["values"]["steps"]
    assert steps == {pseudonym(WATCH): {"sum": 8000.0}, pseudonym(PHONE): {"sum": 7500.0}}
    assert "Synthetic" not in str(found.records)  # sources only as pseudonyms
    assert _observations(mappers._values(activity["2026-12-09"])) == {"loinc:41950-7": 8000.0}
    vitals = _observations(mappers._values(next(r.payload for r in found.records["vitals"])))
    assert vitals == {"kindly:spo2.avg": 96.0, "loinc:8480-6": 128.0, "loinc:8462-4": 82.0}  # the pair once
    body = _observations(mappers._values(next(r.payload for r in found.records["body"])))
    assert body == {"loinc:29463-7": 80.5}  # the last of the day; pounds converted for the first


def test_sleep_counts_for_the_day_of_waking_up_and_workouts_for_their_day():
    found = imported()
    [night] = found.records["sleep"]
    assert night.key == "2026-12-10"
    got = _observations(mappers._sleep(night.payload))
    assert got == {
        "loinc:93832-4": 7.75,
        "kindly:sleep.deep": 90,
        "kindly:sleep.rem": 255,
        "kindly:sleep.light": 120,
        "kindly:sleep.awake": 15,
    }
    [workout] = found.records["workouts"]
    assert workout.key == "2026-12-09"
    assert _observations(mappers._workouts(workout.payload)) == {
        "kindly:training.duration": 42,
        "kindly:training.energy": 410,
    }


def test_entities_and_other_files_are_refused():
    bomb = HEAD.replace("]>", '<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;">]>') + "</HealthData>"
    with pytest.raises(InvalidResponse):
        imported(bomb)
    with pytest.raises(InvalidResponse):
        imported("<?xml version='1.0'?><Other/>")
    with pytest.raises(InvalidResponse):
        AppleHealthSource().import_archive(
            files.Archive(io.BytesIO(zipped(EXPORT, "notes/other.xml"))), "Europe/Berlin"
        )


@pytest.mark.django_db
def test_from_the_upload_to_the_values(client, make_user, settings, tmp_path):
    from health.models import Observation

    settings.FILE_UPLOAD_TEMP_DIR = str(tmp_path)
    settings.FILE_UPLOAD_MAX_MEMORY_SIZE = 0
    alice = make_user("alice@example.com")
    login(client, "alice@example.com")
    reauthenticate(client)
    response = client.post(
        reverse("sources:upload", args=["apple_health"]),
        {"device_tz": "Europe/Berlin", "archive": SimpleUploadedFile("export.zip", zipped(EXPORT), "application/zip")},
    )
    assert response.status_code == 302, response.content.decode()[:500]
    with db_role("kindly_worker"):
        assert files.process_uploads() == 1
    with subject_context(alice.subject_id):
        values = dict(
            Observation.objects.filter(subject_id=alice.subject_id, day="2026-12-09").values_list("concept_id", "value")
        )
        night = Observation.objects.get(subject_id=alice.subject_id, concept_id="loinc:93832-4")
    assert values["loinc:41950-7"] == 8000 and values["loinc:29463-7"] == 80.5
    assert night.day.isoformat() == "2026-12-10" and night.value == 7.75


@pytest.mark.django_db
def test_the_uploads_are_reachable_under_enter(client, make_user):
    make_user("alice@example.com")
    login(client, "alice@example.com")
    assert '"key": "upload"' not in app_page(client, "entry", "/api/v1/home/entry")  # not switched on yet
    from test_sources_ui import reauthenticate

    reauthenticate(client)
    connect = client.post(
        reverse("sources:connect", args=["apple_health"]), {}
    )  # switched on by hand (request, 2026-12-12
    assert connect.status_code in (200, 302)
    page = app_page(client, "entry", "/api/v1/home/entry")
    assert '"key": "upload"' in page  # a group of their own, written by the app (ADR-0166)
    assert reverse("sources:upload", args=["apple_health"]) in page

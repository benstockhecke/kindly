"""
Manual entries (ADR-0039, ADR-0040): every value by hand, one section per
area; body fat from tape and caliper with height, year of birth and
equations from the profile; own entries first; the quick entry.
All values synthetic.
"""

from datetime import date

import pytest
from django.urls import reverse
from django.utils import timezone

from conftest import app_page, db_role, login, start_page
from core.rls import subject_context
from health.body import navy_body_fat, skinfold_body_fat, waist_height
from health.models import Observation
from health.series import per_day
from sharing.models import DataTypeDomain
from sources.models import RawRecord
from sources.sync import payload_hash

pytestmark = pytest.mark.django_db

DAY = "2026-11-02"


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


@pytest.fixture
def client(alice, client):
    login(client, "alice@example.com")
    return client


FIELDS = {
    "weight": "loinc:29463-7",
    "body_fat": "loinc:41982-0",
    "waist": "loinc:8280-0",
    "neck": "kindly:body.neck",
    "hip": "kindly:body.hip",
    "chest": "kindly:skinfold.chest",
    "abdomen": "kindly:skinfold.abdomen",
    "thigh": "kindly:skinfold.thigh",
}


def body(client, **values):
    data = {"area": "body", "body-day": DAY, **{f"body-{FIELDS[k]}": v for k, v in values.items()}}
    return client.post(reverse("health:own"), data, follow=True)


def profile(client, **values):
    data = {"first_name": "Alex", "language": "de", **values}
    return client.post(reverse("personal_settings"), data, follow=True)


def values_of(alice, day=date(2026, 11, 2)) -> dict:
    with subject_context(alice.subject_id):
        return {o.concept_id: (o.value, o.provenance) for o in Observation.objects.filter(day=day)}


def test_navy_formula_and_waist_to_height():
    # A worked example of the metric equation for men: 90 cm waist, 38 cm neck, 180 cm height -> about 19.8 %.
    assert navy_body_fat("male", height_cm=180, waist_cm=90, neck_cm=38) == pytest.approx(19.8, abs=0.1)
    assert navy_body_fat("female", height_cm=168, waist_cm=75, neck_cm=33, hip_cm=100) == pytest.approx(28.0, abs=1.0)
    assert navy_body_fat("female", height_cm=168, waist_cm=75, neck_cm=33) is None  # the hip is needed
    assert navy_body_fat("male", height_cm=180, waist_cm=35, neck_cm=38) is None  # does not fit the equation
    assert navy_body_fat("", height_cm=180, waist_cm=90, neck_cm=38) is None  # not chosen
    assert waist_height(90, 180) == 0.5 and waist_height(90, None) is None


def test_jackson_pollock_from_three_skinfolds():
    # Men: sum 60 mm at 40 years -> density 1.0552 -> about 19.1 %.
    assert skinfold_body_fat("male", age=40, folds={"chest": 15, "abdomen": 25, "thigh": 20}) == pytest.approx(
        19.1, abs=0.1
    )
    # Women: sum 60 mm at 40 years -> density 1.0426 -> about 24.8 %.
    assert skinfold_body_fat("female", age=40, folds={"triceps": 18, "suprailiac": 17, "thigh": 25}) == pytest.approx(
        24.8, abs=0.1
    )
    assert skinfold_body_fat("male", age=None, folds={"chest": 15, "abdomen": 25, "thigh": 20}) is None
    assert skinfold_body_fat("male", age=40, folds={"chest": 15, "abdomen": 25}) is None


def test_the_profile_holds_height_year_of_birth_and_equations(client, alice):
    profile(client, height="180", birth_year="1986", body_formula="male", official_name="Alice Synthetic")
    alice.refresh_from_db()
    assert (alice.birth_year, alice.body_formula, alice.official_name) == (1986, "male", "Alice Synthetic")
    with subject_context(alice.subject_id):
        assert list(Observation.objects.filter(concept_id="loinc:8302-2").values_list("value", flat=True)) == [180.0]
    page = client.get(reverse("personal_settings")).content.decode()
    assert 'value="180' in page
    profile(client, height="180", birth_year="1986", body_formula="male")  # unchanged: no second measurement
    with subject_context(alice.subject_id):
        assert Observation.objects.filter(concept_id="loinc:8302-2").count() == 1


def test_a_body_measurement_calculates_with_the_profile(client, alice):
    profile(client, height="180", birth_year="1986", body_formula="male")
    response = body(client, weight="81,4", waist="90", neck="38", chest="15", abdomen="25", thigh="20")
    page = response.content.decode()
    assert response.status_code == 200 and "Berechnet" in page
    found = values_of(alice)
    assert found["loinc:29463-7"] == (81.4, "self")
    assert found["kindly:skinfold.chest"] == (15.0, "self")
    assert found["kindly:body.waist_height"][0] == 0.5
    assert found["kindly:body.fat_navy"][0] == pytest.approx(19.8, abs=0.1)
    assert found["kindly:body.fat_skinfold"][0] == pytest.approx(19.1, abs=0.1)  # 40 years in 2026


def test_without_the_profile_kindly_says_what_is_missing(client, alice):
    page = app_page(client, "health:own", "/api/v1/health/own")
    assert "deine Körpergröße" in page and "dein Geburtsjahr" in page
    body(client, waist="90", neck="38")
    assert "kindly:body.fat_navy" not in values_of(alice)


def test_implausible_values_are_refused(client, alice):
    assert "plausibel" in body(client, weight="900").content.decode()
    assert values_of(alice) == {}


def test_every_area_has_its_section_and_its_data_type(client, alice):
    found = client.get("/api/v1/health/own").json()
    assert {s["area"] for s in found["sections"]} >= {"body", "activity", "sleep", "nutrition", "vitals"}
    offered = {
        f["code"] for s in found["sections"] for f in s["fields"] + [f for g in s["groups"] for f in g["fields"]]
    }
    assert "kindly:body.fat_navy" not in offered and "loinc:8302-2" not in offered  # calculated, or from the profile
    client.post(
        reverse("health:own"), {"area": "nutrition", "nutrition-kindly:nutrition.energy": "2100", "nutrition-day": DAY}
    )
    assert values_of(alice)["kindly:nutrition.energy"] == (2100.0, "self")
    with subject_context(alice.subject_id):
        record = RawRecord.objects.get(source="kindly")
    assert record.data_type == "entry_nutrition"  # shared exactly with the area nutrition
    assert set(
        DataTypeDomain.objects.filter(source="kindly", data_type="entry_nutrition").values_list("domain", flat=True)
    ) == {"nutrition"}


def test_the_menu_leads_to_the_manual_entries(client):
    assert reverse("health:own") in app_page(client, "health:index", "/api/v1/health/values")


def test_own_entry_counts_first_and_a_strong_deviation_is_pointed_out(client, alice):
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        raw = RawRecord.objects.create(
            subject_id=alice.subject_id,
            source="garmin",
            external_account_id="acc",
            data_type="weight",
            source_key="w",
            payload={},
            payload_sha256=payload_hash({}),
            occurred_at=timezone.now(),
            first_seen_at=timezone.now(),
            last_seen_at=timezone.now(),
        )
        Observation.objects.create(
            subject_id=alice.subject_id,
            raw_record=raw,
            source="garmin",
            mapper="test@1",
            provenance="wearable",
            tz="Europe/Berlin",
            concept_id="loinc:29463-7",
            day=date(2026, 11, 2),
            value=70.0,
            original_value=70.0,
        )
    response = body(client, weight="90")
    assert "weicht stark" in response.content.decode()
    with subject_context(alice.subject_id):
        rows = list(
            Observation.objects.filter(concept_id="loinc:29463-7").values(
                "concept_id", "day", "value", "source", "provenance"
            )
        )
    assert per_day(rows)["loinc:29463-7"][date(2026, 11, 2)] == (90.0, "kindly")
    # the person can still put the device first
    assert per_day(rows, prefer={"loinc:29463-7": ["garmin", "kindly"]})["loinc:29463-7"][date(2026, 11, 2)] == (
        70.0,
        "garmin",
    )


def test_an_entry_can_be_deleted(client, alice):
    body(client, weight="80")
    with subject_context(alice.subject_id):
        pk = RawRecord.objects.get(source="kindly").pk
    client.post(reverse("health:own_delete", args=[pk]))
    assert values_of(alice) == {}


def test_quick_entry_takes_any_value_and_the_caliper(client, alice):
    from home.models import HomeLayout

    profile(client, birth_year="1986", body_formula="male")
    client.post(reverse("home:add"), {"type": "quick_entry"})
    with subject_context(alice.subject_id):
        entry = [w for w in HomeLayout.objects.get().widgets if w["type"] == "quick_entry"][-1]
    client.post(reverse("home:settings", args=[entry["id"]]), {"entry": "caliper"})
    page = start_page(client)
    assert '"code": "kindly:skinfold.chest"' in page and '"code": "kindly:skinfold.triceps"' not in page
    response = client.post(
        reverse("home:entry"),
        {
            "entry": "caliper",
            "kindly:skinfold.chest": "15",
            "kindly:skinfold.abdomen": "25",
            "kindly:skinfold.thigh": "20",
            "day": DAY,
        },
        follow=True,
    )
    assert "Berechnet" in response.content.decode()
    assert values_of(alice)["kindly:body.fat_skinfold"][0] == pytest.approx(19.1, abs=0.1)
    client.post(reverse("home:settings", args=[entry["id"]]), {"entry": "loinc:40443-4"})
    with subject_context(alice.subject_id):
        entry = [w for w in HomeLayout.objects.get().widgets if w["id"] == entry["id"]][0]
    assert entry["s"] == {"entry": "loinc:40443-4"}
    client.post(reverse("home:settings", args=[entry["id"]]), {"entry": "kindly:body.fat_navy"})  # calculated: no
    with subject_context(alice.subject_id):
        entry = [w for w in HomeLayout.objects.get().widgets if w["id"] == entry["id"]][0]
    assert entry["s"] == {"entry": "body"}


# --- Energy burned from diary and weight -----------------------------------------------------------


def _synthetic(days=40, intake=2500.0, loss_per_day=0.1, watch=3500.0, gap_days=(), incomplete=()):
    import numpy as np

    rng = np.random.default_rng(3)
    start = date(2026, 9, 1)
    eaten, burned, weight = {}, {}, {}
    from datetime import timedelta

    for i in range(days):
        day = start + timedelta(days=i)
        burned[day] = watch
        if i not in gap_days:
            eaten[day] = 600.0 if i in incomplete else intake + float(rng.normal(0, 150))
        weight[day] = 85 - loss_per_day * i + float(rng.normal(0, 0.4))  # water: daily noise
    return eaten, burned, weight, start


def test_energy_burned_follows_from_intake_and_weight_trend():
    from datetime import timedelta

    from analysis.energy import estimate

    eaten, burned, weight, start = _synthetic(incomplete=(30,))
    found = estimate(eaten, burned, weight, start + timedelta(days=39))
    assert found["ok"] and found["incomplete"] == [start + timedelta(days=30)]  # the forgotten meal is left out
    assert found["value"] == pytest.approx(2500 + 770, abs=150)  # 0.1 kg per day = 770 kcal
    assert found["low"] < found["value"] < found["high"]
    assert found["gap"] == pytest.approx(3500 - found["value"])


def test_too_few_diary_days_or_weighings_give_no_estimate():
    from datetime import timedelta

    from analysis.energy import estimate

    eaten, burned, weight, start = _synthetic(gap_days=range(10, 20))
    found = estimate(eaten, burned, weight, start + timedelta(days=27))
    assert not found["ok"] and found["reasons"] == ["diary"]
    eaten, burned, weight, start = _synthetic()
    few = {d: v for i, (d, v) in enumerate(sorted(weight.items())) if i % 5 == 0}
    found = estimate(eaten, burned, few, start + timedelta(days=39))
    assert not found["ok"] and found["reasons"] == ["weight"]


def test_energy_page_explains_what_is_missing_and_adds_the_tab(client, alice):
    assert b'id="app"' in client.get(reverse("analysis:energy")).content
    page = client.get("/api/v1/analysis/energy").json()
    assert "Nicht genug Daten" in page["document"] and "Ernährungstagebuch" in page["document"] and not page["has_tab"]
    none = client.post("/api/v1/analysis/energy/tab").json()
    assert none["href"] == "" and none["said"][0]["level"] == "error"  # no values yet: no tab, said why
    advice = client.get("/api/v1/analysis/advice").json()
    assert len(advice) >= 5 and all(a["sources"] and a["condition"] for a in advice)
    response = client.post(reverse("analysis:energy_tab"), follow=True)
    assert response.status_code == 200  # no values yet: no tab, a message


def test_manual_entries_over_the_api_are_read_and_checked_like_the_form(client, alice):
    def enter(area, values, day=DAY, time=""):
        body = {"area": area, "day": day, "time": time, "values": values}
        return client.post("/api/v1/health/own", body, content_type="application/json")

    refused = enter("body", {"loinc:29463-7": "900"}).json()
    assert refused["saved"] is False and "plausibel" in refused["errors"]["loinc:29463-7"][0]
    assert enter("body", {}).json()["errors"][""]  # at least one value
    assert "day" in enter("body", {"loinc:29463-7": "80"}, day="2999-01-01").json()["errors"]  # not in the future
    assert "day" in enter("body", {"loinc:29463-7": "80"}, day="soon").json()["errors"]
    assert values_of(alice) == {}
    assert enter("weather", {"x": "1"}).status_code == 404
    stored = enter("body", {"loinc:29463-7": "81,4"}, time="07:30").json()
    assert stored["saved"] is True and stored["errors"] == {} and stored["said"][0]["text"].startswith("Gespeichert")
    assert values_of(alice)["loinc:29463-7"] == (81.4, "self")
    rows = client.get("/api/v1/health/own").json()["rows"]
    assert len(rows) == 1 and rows[0]["items"][0].startswith("Körpergewicht: 81,4") and rows[0]["at"]
    # only the person's own entries can be deleted
    assert client.delete("/api/v1/health/own/999999").status_code == 404
    gone = client.delete(f"/api/v1/health/own/{rows[0]['id']}").json()
    assert gone["saved"] is True and values_of(alice) == {}

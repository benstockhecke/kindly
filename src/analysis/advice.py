"""
Suggestions for one's own well-being (ADR-0034), only from qualified
scientific findings: guidelines, consensus statements, meta-analyses and
large cohort studies, each named with its source. General suggestions for
adults, never a therapy: no diagnosis, no medication, no treatment of an
illness (medical device law, ADR-0032).

A suggestion appears when the person's own data meets its condition; the
page "What can help" lists all of them with their sources for anyone who
wants to know more.

The data alone is not enough (ADR-0179: 150 minutes of exercise are no advice for somebody who is ill):
every suggestion names the circumstances in which it rests (``QUIET``), and the page says so instead of staying
silent without a word.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from django.utils.translation import gettext_lazy as _

from core.circumstances import ILL, MINOR, PACING, POSTPARTUM, PREGNANT, PULSE_MEDS, RECOVERING, SHIFTS

WATSON_2015 = (
    "Watson, N. F. et al. (2015). Recommended Amount of Sleep for a Healthy Adult: A Joint Consensus "
    "Statement of the American Academy of Sleep Medicine and Sleep Research Society. Sleep, 38(6), "
    "843–844.",
    "https://doi.org/10.5665/sleep.4716",
)
WINDRED_2024 = (
    "Windred, D. P. et al. (2024). Sleep regularity is a stronger predictor of mortality risk than sleep "
    "duration: A prospective cohort study. Sleep, 47(1), zsad253.",
    "https://doi.org/10.1093/sleep/zsad253",
)
PHILLIPS_2017 = (
    "Phillips, A. J. K. et al. (2017). Irregular sleep/wake patterns are associated with poorer academic "
    "performance and delayed circadian and sleep/wake timing. Scientific Reports, 7, 3216.",
    "https://doi.org/10.1038/s41598-017-03171-4",
)
PALUCH_2022 = (
    "Paluch, A. E. et al. (2022). Daily steps and all-cause mortality: a meta-analysis of 15 international "
    "cohorts. The Lancet Public Health, 7(3), e219–e228.",
    "https://doi.org/10.1016/S2468-2667(21)00302-9",
)
WHO_2020 = (
    "Bull, F. C. et al. (2020). World Health Organization 2020 guidelines on physical activity and sedentary "
    "behaviour. British Journal of Sports Medicine, 54(24), 1451–1462.",
    "https://doi.org/10.1136/bjsports-2020-102955",
)
PIETILA_2018 = (
    "Pietilä, J. et al. (2018). Acute Effect of Alcohol Intake on Cardiovascular Autonomic Regulation "
    "During the First Hours of Sleep in a Large Real-World Sample of Finnish Employees. JMIR Mental "
    "Health, 5(1), e23.",
    "https://doi.org/10.2196/mental.9519",
)

SLEEP, STEPS = "obs:loinc:93832-4", "obs:loinc:41950-7"
MODERATE, VIGOROUS = "obs:kindly:activity.moderate_minutes", "obs:kindly:activity.vigorous_minutes"
SRI_LOW = 74  # lower quarter in the UK Biobank (median 81, interquartile range 73.8–86.3; Windred et al. 2024)


@dataclass(frozen=True)
class Advice:
    key: str
    title: object
    text: object  # the suggestion, one or two sentences
    more: object  # for anyone who wants to know more: what was found and how sure it is
    evidence: object  # kind of evidence, e.g. "consensus statement of two professional societies"
    sources: tuple = ()
    condition: object = ""  # when kindly shows it, in words

    @property
    def rests(self) -> str:
        """When kindly does not show it, in words (from ``QUIET``)."""
        return ", ".join(str(WHEN[c]) for c in WHEN if c in QUIET[self.key])


ALL = (
    Advice(
        "sleep_duration",
        _("Sleep of seven hours or more"),
        _(
            "Your nights were shorter than seven hours on average this week. If you can, plan a little more time "
            "for sleep, for example by going to bed earlier on a few evenings."
        ),
        _(
            "The American Academy of Sleep Medicine and the Sleep Research Society reviewed the research and "
            "recommend at least seven hours of sleep per night for adults on a regular basis. Regularly less goes "
            "with more weight gain, high blood pressure, poorer mood and more accidents. Some people need more; "
            "single short nights are normal."
        ),
        _("Consensus statement of two professional societies"),
        (WATSON_2015,),
        _("7-day average of sleep duration below 7 hours"),
    ),
    Advice(
        "sleep_regularity",
        _("Regular times for sleep"),
        _(
            "Your sleep times varied a lot recently. Going to bed and getting up at similar times, also at the "
            "weekend, is one of the simplest things for good sleep."
        ),
        _(
            "The Sleep Regularity Index measures how alike two days are in sleep and waking. In 60,977 people of the "
            "UK Biobank (median 81) those in the most irregular fifth had a clearly higher risk of dying in the "
            "following years than all others, even after accounting for lifestyle and health; regularity predicted "
            "it better than sleep duration. In students, irregular sleep went with later sleep times and poorer "
            "performance. These are observations: they show a connection, not that more regularity alone protects."
        ),
        _("Large cohort study with measured sleep"),
        (WINDRED_2024, PHILLIPS_2017),
        _("Sleep Regularity Index of the last month below 74 (the lower quarter in the UK Biobank)"),
    ),
    Advice(
        "steps",
        _("More steps in everyday life"),
        _(
            "You walked fewer than 7,000 steps a day on average this week. Every additional walk counts, for "
            "example a part of the way to work or a short round after lunch."
        ),
        _(
            "A meta-analysis of 15 cohorts with 47,471 adults found a progressively lower risk of dying the more "
            "steps people took per day, levelling off at about 6,000 to 8,000 steps in people of 60 and older and "
            "about 8,000 to 10,000 in younger people. The speed of walking added little beyond the number. These "
            "are observations; people who walk more also differ in other ways."
        ),
        _("Meta-analysis of 15 cohort studies"),
        (PALUCH_2022,),
        _("7-day average below 7,000 steps"),
    ),
    Advice(
        "activity",
        _("150 minutes of exercise a week"),
        _(
            "Your active minutes stayed below 150 this week. Brisk walking, cycling or swimming count; spread over "
            "the week, that is about 20 minutes a day."
        ),
        _(
            "The World Health Organization recommends 150 to 300 minutes of moderate or 75 to 150 minutes of "
            "vigorous activity a week for adults, plus muscle-strengthening activities on two days. Any activity is "
            "better than none, and more brings additional benefit. The guideline rests on systematic reviews of "
            "the research."
        ),
        _("Guideline of the World Health Organization"),
        (WHO_2020,),
        _("moderate minutes plus twice the vigorous minutes of the last 7 days below 150 (as the WHO counts)"),
    ),
    Advice(
        "recovery",
        _("Time to recover"),
        _(
            "For some days now, your heart rate variability or resting heart rate and another value have been "
            "outside your normal range, on the side that goes with strain. Perhaps your "
            "body needs a little more rest now: an easier training day, an early night, and alcohol rather not in "
            "the evening."
        ),
        _(
            "Heart rate variability at night falls and resting heart rate rises after strain, short nights, illness "
            "and alcohol. In 4,098 Finnish employees measured in everyday life, alcohol in the evening lowered the "
            "heart rate variability of the first hours of sleep and raised the heart rate, the more, the more they "
            "drank. If you feel ill, talk to your doctor."
        ),
        _("Training guidance in sport from small studies; the effect of alcohol from a large study in everyday life"),
        (PIETILA_2018,),
        _(
            "for at least three days, two values outside their normal range on the side of strain, at least one "
            "of them night HRV or resting heart rate"
        ),
    ),
)
BY_KEY = {a.key: a for a in ALL}

# The circumstances in which a suggestion rests (ADR-0179). The reasons, each in a line:
# * ill: few steps, little exercise and short or scattered nights are the illness, and rest is what helps;
#   strained values are expected (the usual range leaves these days out anyway).
# * recovering (a week after): the week's sums still hold days of being ill; exercise returns step by step.
# * pregnant: the thresholds come from studies of adults who were not pregnant; resting pulse rises and HRV falls
#   in a normal pregnancy. Exercise in pregnancy is recommended, but what suits is a question for doctor or midwife.
# * the first twelve weeks after a birth: the nights belong to the child, the body recovers.
# * pacing (ME/CFS, Long Covid and the like): more exertion can make things worse; no "more" from kindly.
# * shifts: regular sleep times are not in the person's hands.
# * under 18: the sources are about adults (children need more sleep and other amounts of exercise).
_MOVE = frozenset({ILL, RECOVERING, PREGNANT, POSTPARTUM, PACING, MINOR})
QUIET = {
    "sleep_duration": frozenset({ILL, POSTPARTUM, MINOR}),
    "sleep_regularity": frozenset({ILL, POSTPARTUM, SHIFTS, MINOR}),
    "steps": _MOVE,
    "activity": _MOVE,
    "recovery": frozenset({ILL, RECOVERING, PREGNANT, POSTPARTUM, MINOR, PULSE_MEDS}),
}
# In words, for "What can help": "kindly does not show this …"
WHEN = {
    ILL: _("while you are ill"),
    RECOVERING: _("in the week after an illness"),
    PREGNANT: _("in pregnancy"),
    POSTPARTUM: _("in the first twelve weeks after a birth"),
    SHIFTS: _("while you work night shifts or changing shifts"),
    PACING: _("while you divide your energy (the topic “Dividing your energy”)"),
    MINOR: _("under the age of 18"),
    PULSE_MEDS: _("while you take a medication that slows the pulse (a beta blocker, for example)"),
}
# What the page says instead of the suggestions that rest: one sentence per circumstance that holds one back.
NOTES = (
    (
        ILL,
        _(
            "You noted that you are ill. Suggestions about exercise and sleep rest until you are well again and, "
            "for exercise, a week longer. Rest comes first now."
        ),
    ),
    (
        RECOVERING,
        _(
            "You were ill until a few days ago. Suggestions for more exercise rest for a week after an illness; "
            "start again gently, the way you feel."
        ),
    ),
    (
        PREGNANT,
        _(
            "You noted that you are pregnant. The general suggestions about exercise and recovery are not made "
            "for a pregnancy and rest; your doctor or midwife knows what suits you now."
        ),
    ),
    (POSTPARTUM, _("In the first weeks after a birth the general suggestions about sleep and exercise rest.")),
    (
        PACING,
        _("You divide your energy. Suggestions for more exercise rest: more is not better for everybody."),
    ),
    (
        SHIFTS,
        _("You work shifts. The suggestion of regular sleep times rests, since your times follow the shift plan."),
    ),
    (MINOR, _("These suggestions are written for adults and rest.")),
    (
        PULSE_MEDS,
        _(
            "You take a medication that slows the pulse. The suggestion of time to recover reads the resting pulse "
            "and the heart rate variability, which such a medication changes, and rests."
        ),
    ),
)
assert set(QUIET) == set(BY_KEY) and {c for c, _text in NOTES} == set(WHEN)


def _mean(week, code):
    """The mean of the last 7 days, if at least 4 have a value."""
    if code not in week:
        return None
    values = week[code].dropna()
    return float(values.mean()) if len(values) >= 4 else None


def for_person(status: dict | None, now: frozenset = frozenset()) -> list[Advice]:
    """The suggestions for the person now (in their context): the data meets the condition and none of their
    circumstances ``now`` (core.circumstances.of) speaks against it. ``status``: present.daily_status of today."""
    return suggest(status, now)[0]


def suggest(status: dict | None, now: frozenset = frozenset()) -> tuple[list[Advice], list[str]]:
    """(the suggestions shown, what the page says about those that rest)."""
    met = _met(status)
    resting = {c for a in met for c in QUIET[a.key] & now}
    return [a for a in met if not QUIET[a.key] & now], [str(text) for c, text in NOTES if c in resting]


def _met(status: dict | None) -> list[Advice]:
    """The suggestions whose condition the person's data meets now."""
    from django.utils import timezone

    from . import data

    today = timezone.localdate()
    frame = data.matrix([SLEEP, STEPS, MODERATE, VIGOROUS], today - timedelta(days=6))
    found = []
    if len(frame):
        week = frame.loc[str(today - timedelta(days=6)) : str(today)]  # the last 7 days, nothing older
        sleep = _mean(week, SLEEP)
        if sleep is not None and sleep < 7:
            found.append(BY_KEY["sleep_duration"])
        steps = _mean(week, STEPS)
        if steps is not None and steps < 7000:
            found.append(BY_KEY["steps"])
        if MODERATE in week or VIGOROUS in week:
            days = week.reindex(columns=[MODERATE, VIGOROUS]).dropna(how="all")
            if len(days) >= 5:
                minutes = days[MODERATE].fillna(0).sum() + 2 * days[VIGOROUS].fillna(0).sum()
                if minutes < 150:
                    found.append(BY_KEY["activity"])
    status = status or {}
    sleep_status = status.get("sleep") or {}
    months = sleep_status.get("months_raw") or []
    sri = months[-1]["sri"] if months else sleep_status.get("sri")
    if sri is not None and sri < SRI_LOW:
        found.append(BY_KEY["sleep_regularity"])
    normal = status.get("normal") or {}
    # the same condition as the hint on the analysis page: two values on their worse side for some days
    # (AN-08); one value alone outside its band is common and no reason for advice
    if normal.get("together") and any(
        i["attention"] and i["code"] in ("obs:kindly:hrv.night_rmssd", "obs:loinc:40443-4")
        for i in normal.get("items", [])
    ):
        found.append(BY_KEY["recovery"])
    return found

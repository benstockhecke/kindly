"""
What the public page of each target group says (Zielgruppen Z0.4, ADR-0122): benefit, pictures with synthetic
data, privacy in plain words. Only describing what kindly does: no promise of an effect, no disease named as
something kindly treats (HWG, MDR; tests/test_legal_wording.py checks these texts).

A topic's page exists while its package is offered (an operator switch can hold a topic back). "recovery" has
no public page on purpose: it starts only together with a counselling service (Z10).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from django.utils.translation import gettext_lazy as _


@dataclass(frozen=True)
class Page:
    key: str  # the package
    title: object
    lead: object
    points: tuple
    pros: object  # what the professionals get
    screens: tuple = field(default_factory=tuple)  # (static path, description)


PAGES = {
    p.key: p
    for p in (
        Page(
            "sleep",
            _("For people with a CPAP device"),
            _(
                "Your nights from the CPAP device and your watch in one place, in calm words, and the usage report for "
                "the sleep lab on one page."
            ),
            (
                _("Usage, mask leak and breathing pauses per hour from the device's SD card, night by night."),
                _("Sleep from your watch next to it, so you see the whole night."),
                _("Your own course compared with your own weeks, no judgement."),
                _("One page for your appointment, printed or shared."),
            ),
            _("The sleep lab sees the usage and the device's values over the weeks you choose."),
            (
                (
                    "public/sleep-1.png",
                    _(
                        "The sleep topic with sleep duration, CPAP usage and breathing pauses over four weeks (synthetic data)"
                    ),
                ),
            ),
        ),
        Page(
            "menopause",
            _("For the years around the last period"),
            _(
                "Hot flushes and night sweats noted in seconds, next to your sleep, with a questionnaire you can take to "
                "your gynaecologist."
            ),
            (
                _("A short entry a day: hot flushes, night sweats, mood, sleep. No watch needed."),
                _("The MRS questionnaire once a month, as a course over time."),
                _("Strength training as a suggestion for your week, never as a duty."),
                _("One page for your appointment."),
            ),
            _("Your gynaecologist sees the MRS course, hot flushes, sleep and mood for the weeks you choose."),
            (("public/menopause-1.png", _("The menopause page with hot flushes and sleep (synthetic data)")),),
        ),
        Page(
            "fitness",
            _("For training with body and mind in view"),
            _(
                "Trainings, load, sleep and recovery side by side, and on a day you ask for it, a few options for what "
                "could do you good, explained from your own data."
            ),
            (
                _("Trainings from Garmin, Polar or Hevy, load over the weeks."),
                _("Sleep, resting heart rate and HRV next to it."),
                _("How you feel counts first: your own answer comes before the numbers."),
                _("A plan from your coach or therapist, with “How was it?” after each session."),
            ),
            _("Your coach or therapist sees done days, effort and mood after the sessions."),
            (),
        ),
        Page(
            "alcohol",
            _("For drinking less"),
            _(
                "Note drinks in standard glasses, see your nights next to them and try four weeks without, calmly and "
                "without moral."
            ),
            (
                _("Beer, wine, sparkling wine or spirits in a tap, with grams of alcohol."),
                _("Your sleep and your heart rate at night next to the evenings."),
                _("The self-experiment “four weeks without”: before and during, from your own data."),
                _("No pressure: nothing counts how many days in a row."),
            ),
            _("If you want, your doctor or counsellor sees the weeks you choose."),
            (),
        ),
        Page(
            "headache",
            _("For people with headaches"),
            _(
                "A headache diary per attack, the days with acute medication per month and your sleep, cycle and stress "
                "in the same view, for your neurologist."
            ),
            (
                _("Start, duration, strength, kind, accompanying symptoms, acute medication and how it worked."),
                _("Days with acute medication per month, shown plainly."),
                _("Sleep, cycle, stress and weather on the same days, as your own course."),
                _("One page for the neurology appointment."),
            ),
            _("Your neurologist sees attacks, days with acute medication and the weeks around them."),
            (),
        ),
        Page(
            "energy",
            _("For dividing your energy"),
            _("Daily strain from steps and heart rate next to how exhausted you feel, with very few entries a day."),
            (
                _("A short entry in the diary is enough; nothing is required."),
                _("Your own heart rate limit, set by you or your doctor, and the time above it."),
                _("The days after a big strain, described as they were."),
                _("One page for your GP: a week of strain and how you felt."),
            ),
            _("Your GP sees a week of strain and how you felt, for the weeks you choose."),
            (),
        ),
        Page(
            "adhd",
            _("For everyday life and focus"),
            _("Your day from calendar and tasks on one page, medication times next to sleep, heart rate and mood."),
            (
                _("Appointments and tasks from Todoist, ClickUp or a calendar, today at a glance."),
                _("Medication times next to sleep, heart rate and mood, without judging anything."),
                _("Short entries, few steps."),
                _("One page for your appointment."),
            ),
            _("Your psychiatrist sees the course of sleep, mood and medication times for the weeks you choose."),
            (),
        ),
        Page(
            "smokefree",
            _("For a life without smoking"),
            _("Your stop date, cravings in the diary and how your resting heart rate, HRV and sleep develop since."),
            (
                _("The stop date as the start of your own course."),
                _("Cravings in a short entry, when you want."),
                _("Resting heart rate, HRV and sleep before and since the stop."),
                _("No counters, no pressure: one calm sentence about your course."),
            ),
            _("If you want, your doctor sees the weeks since the stop."),
            (),
        ),
        Page(
            "shiftwork",
            _("For people working shifts"),
            _("Your shift plan from the calendar, and sleep and daylight per kind of shift: early, late, night, off."),
            (
                _("Shifts as a recurring entry or from your calendar."),
                _("Sleep and daylight per kind of shift, as your own course."),
                _("The analyses take the shift into account."),
                _("One page for your appointment."),
            ),
            _("Your company or family doctor sees sleep per kind of shift for the weeks you choose."),
            (),
        ),
        Page(
            "glucose",
            _("For your glucose next to sleep, training and meals"),
            _(
                "Your glucose course from the sensor next to sleep, training and meals, and the time in your own target "
                "range, set by you or your doctor."
            ),
            (
                _("Dexcom through its official interface, or the LibreView export as a file."),
                _("Sleep, training and meals on the same days."),
                _("Time in your own target range, as entered by you or your doctor."),
                _("No advice on insulin, no warnings, no forecasts."),
            ),
            _("Your diabetes practice sees glucose with sleep and training for the weeks you choose."),
            (),
        ),
    )
}

PROMISES = (
    _("Stored on the server of whoever runs this, not in the cloud of a device maker."),
    _("Never sold, no advertising, no tracking."),
    _("Take all your data with you or delete it, at any time."),
    _("You decide what anyone else sees, and you can end it at any time."),
)

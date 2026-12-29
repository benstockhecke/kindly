"""
The API of the diary (ADR-0162, ADR-0041): today (how are you right now, today's entries, the look back on the
day), the month, one day, the weekly card, and saving or deleting an entry. The logic is the pages'
(mind.views: diary_data, save_moment, save_review, delete_entry, month_data, day_data, week_data), so the calm
pointers after an entry are the same everywhere. Nothing is sent anywhere, nobody is alerted.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from django.http import QueryDict
from ninja import Router, Schema
from ninja.errors import HttpError

from core.said import Outcome, outcome

router = Router(tags=["mind"])


class Moment(Schema):
    ratings: dict[str, int]  # the sliders the person moved: {question key: 0 to 100}
    emotions: list[str] = []
    context: list[str] = []
    skills: list[str] = []
    helped: int | None = None  # 0 no, 1 somewhat, 2 clearly
    note: str = ""
    at: str = ""  # another time than now: "2026-12-11T09:30"


class Review(Schema):
    day: str = ""  # today when empty
    ratings: dict[str, int] = {}  # sliders moved, urges and yes/no chosen
    texts: dict[str, str] = {}
    skills: list[str] = []
    helped: int | None = None
    note: str = ""


class DiaryScale(Schema):
    """A slider of the diary: 0 to 100 in steps of five, with examples for each step."""

    key: str
    text: str
    low: str
    high: str
    examples: dict[str, str]
    value: int | None  # what was answered (the look back); None: not given


class DiaryLevel(Schema):
    """An urge (0 to ``maximum``) or a yes/no question of the look back; every answer is voluntary."""

    key: str
    text: str
    yesno: bool
    low: str
    high: str
    maximum: int
    value: int | None


class DiaryText(Schema):
    key: str
    text: str
    value: str


class DiaryWord(Schema):
    key: str
    label: str


class DiaryWordGroup(Schema):
    name: str
    words: list[DiaryWord]


class DiaryRating(Schema):
    label: str
    value: str
    quiet: bool  # urges: shown plainly, not as a headline


class DiaryAnswer(Schema):
    label: str
    value: str


class DiaryEntry(Schema):
    key: str
    review: bool  # the look back on the day; else a moment
    time: str
    ratings: list[DiaryRating]
    no_urges: bool
    skills: list[str]
    helped: str
    emotions: list[str]
    context: list[str]
    unreadable: bool  # the note cannot be read (key missing)
    answers: list[DiaryAnswer]
    note: str


class DiaryToday(Schema):
    today: date
    now: str  # local time, the latest an entry can be
    evening: bool
    moment_scales: list[DiaryScale]
    day_scales: list[DiaryScale]
    day_levels: list[DiaryLevel]
    day_texts: list[DiaryText]
    day_note: str
    reviewed: bool
    day_skills: list[str]
    day_helped: int | None
    emotions: list[DiaryWordGroup]
    context: list[DiaryWord]
    skills: list[DiaryWordGroup] | None  # the person's skills by zone; None without the topic "tension"
    todays: list[DiaryEntry]
    help: str  # the line to help, HTML of the server's own template


class DiaryMonthDay(Schema):
    day: date
    label: str
    inside: bool
    today: bool
    future: bool
    mood: int | None  # the mean of the day
    energy: int | None
    tension: int | None  # the highest of the day
    marks: str  # "2 moments · look back · ✎"


class DiaryMonthLink(Schema):
    month: str
    name: str


class DiaryMonth(Schema):
    title: str
    weeks: list[list[DiaryMonthDay]]
    weekdays: list[str]
    previous: DiaryMonthLink
    following: DiaryMonthLink | None
    this_month: bool


class DiaryDayLink(Schema):
    day: date
    label: str


class DiaryDay(Schema):
    day: date
    title: str
    month: str
    entries: list[DiaryEntry]
    previous: DiaryDayLink
    following: DiaryDayLink | None
    is_today: bool


class DiaryWeekRow(Schema):
    label: str
    cells: list[str]  # "" for a day without an entry, which is not zero
    context: bool  # sleep, steps: from the sources


class DiaryWeekCard(Schema):
    offset: int
    title: str
    mood: int | None
    instability: int | None  # mean change from one entry to the next
    moments: int
    days: list[str]
    rows: list[DiaryWeekRow]


class SkillShown(Schema):
    key: str
    name: str
    text: str
    caution: bool  # the note of caution applies (cold, pain stimuli)
    kit: bool
    seen: str  # what the diary of the last twelve months says about it; "" when never noted


class SkillZone(Schema):
    zone: str  # "High tension (70 and more)"
    skills: list[SkillShown]


class SkillsKit(Schema):
    put_in: list[SkillShown]  # helped several times: suggested for the kit
    rarely: list[SkillShown]  # in the kit, rarely helped
    kit: list[SkillZone]
    all: list[SkillZone]
    zones: list[DiaryWord]
    caution: str
    any_seen: bool
    mid: int  # medium tension from
    high: int


class SkillIn(Schema):
    name: str
    zone: str


class LimitsIn(Schema):
    mid: int
    high: int


class CrisisSection(Schema):
    key: str
    label: str
    value: str


class CrisisSkill(Schema):
    name: str
    zone: str
    text: str
    caution: bool


class CrisisContact(Schema):
    name: str
    organisation: str
    phone: str


class CrisisPlan(Schema):
    sections: list[CrisisSection]
    filled: bool
    unreadable: bool  # stored, but cannot be read (key missing)
    kit: list[CrisisSkill] | None  # None: the person does not use skills
    caution: str
    people: list[CrisisContact]


class CrisisIn(Schema):
    sections: dict[str, str]


class ActivityShown(Schema):
    key: str
    title: str
    when: str  # "Fr, 11.12. · joy and leisure"
    day: str
    skipped: bool
    pleasure: int | None
    mastery: int | None


class Activities(Schema):
    today: date
    open: list[ActivityShown]
    coming: list[ActivityShown]
    finished: list[ActivityShown]
    areas: list[DiaryWord]


class ActivityIn(Schema):
    title: str
    day: str = ""
    area: str = ""


class ActivityDone(Schema):
    pleasure: int | None = None  # 0 to 10
    mastery: int | None = None


class ExerciseCard(Schema):
    key: str
    title: str
    minutes: int
    length: str  # "3 minutes"
    summary: str


class ExerciseDetail(ExerciseCard):
    steps: list[str]
    origin: str  # where the exercise comes from
    breath: bool  # with the breathing circle
    choices: list[int]  # minutes to choose from


class PracticeIn(Schema):
    minutes: int | None = None
    before: int | None = None  # how tense, 0 to 10; optional
    after: int | None = None


class StressHigh(Schema):
    label: str
    count: str


class StressHelp(Schema):
    key: str
    title: str
    text: str


class StressPreset(Schema):
    key: str
    label: str
    href: str


class StressPage(Schema):
    scale: DiaryScale
    sources: list[DiaryWord]
    exercises: list[ExerciseCard]  # the first few; none without the module "mindfulness"
    empty: bool  # nothing noted in the last four weeks yet
    felt: str
    body: str
    high: list[StressHigh]  # what was going on at high stress
    high_note: str
    helps: list[StressHelp]
    presets: list[StressPreset]  # ready-made self-experiments


def _post(ratings: dict[str, int], **fields) -> QueryDict:
    post = QueryDict(mutable=True)
    for key, value in ratings.items():
        post[key] = str(value)
        post[f"{key}_set"] = "1"  # a slider counts only when touched; the app sends only those
    for key, value in fields.items():
        if isinstance(value, list):
            post.setlist(key, value)
        elif value is not None:
            post[key] = str(value)
    return post


@router.get("/diary", response=DiaryToday, operation_id="mind_diary")
def diary(request):
    from .views import diary_data

    return diary_data(request)


@router.post("/moment", response=Outcome, operation_id="mind_moment")
def moment(request, data: Moment):
    from .views import save_moment

    save_moment(
        request,
        _post(
            data.ratings,
            emotions=data.emotions,
            context=data.context,
            skills=data.skills,
            helped=data.helped,
            note=data.note,
            at=data.at,
        ),
    )
    return outcome(request)


@router.put("/review", response=Outcome, operation_id="mind_review")
def review(request, data: Review):
    """The look back on a day: one per day, saving replaces it; with nothing entered an earlier one is removed."""
    from .views import save_review

    save_review(
        request, _post(data.ratings, day=data.day, skills=data.skills, helped=data.helped, note=data.note, **data.texts)
    )
    return outcome(request)


@router.delete("/entries/{key}", response=Outcome, operation_id="mind_entry_delete")
def delete(request, key: str):
    from .views import delete_entry

    if not delete_entry(request, key):
        raise HttpError(404, "no such entry")
    return outcome(request)


@router.get("/month", response=DiaryMonth, operation_id="mind_month")
def month(request, m: str = ""):
    from .views import month_data

    return month_data(request.user, m)


@router.get("/day/{day}", response=DiaryDay, operation_id="mind_day")
def day(request, day: str):
    from .views import day_data

    found = day_data(request.user, day)
    if found is None:
        raise HttpError(404, "no such day")
    return found


@router.get("/week", response=DiaryWeekCard, operation_id="mind_week")
def week(request, w: int = 0):
    from .views import week_data

    return week_data(request.user, w)


@router.get("/skills", response=SkillsKit, operation_id="mind_skills")
def skills(request):
    from .views import skills_data

    return skills_data(request.user)


def _skills(request, **fields):
    from .views import act_skills

    act_skills(request, _post({}, **fields))
    return outcome(request)


@router.post("/skills", response=Outcome, operation_id="mind_skill_add")
def add_skill(request, data: SkillIn):
    """An own skill for one level of tension; its name is stored encrypted."""
    return _skills(request, action="add", name=data.name, zone=data.zone)


@router.put("/skills/limits", response=Outcome, operation_id="mind_skill_limits")
def limits(request, data: LimitsIn):
    return _skills(request, action="limits", mid=data.mid, high=data.high)


@router.post("/skills/{key}/{action}", response=Outcome, operation_id="mind_skill_act")
def change_skill(request, key: str, action: Literal["kit_in", "kit_out", "remove"]):
    return _skills(request, action=action, key=key)


@router.get("/crisis", response=CrisisPlan, operation_id="mind_crisis")
def crisis(request):
    from .views import crisis_data

    return crisis_data(request)


@router.put("/crisis", response=Outcome, operation_id="mind_crisis_save")
def save_crisis(request, data: CrisisIn):
    """The crisis plan, stored encrypted; kindly sends it to nobody and raises no alarm."""
    from . import views

    views.save_crisis(request, _post({}, **data.sections))
    return outcome(request)


@router.get("/activities", response=Activities, operation_id="mind_activities")
def activities(request):
    from .views import activities_data

    return activities_data(request.user)


def _activities(request, **fields):
    from .views import act_activities

    act_activities(request, _post({}, **fields))
    return outcome(request)


@router.post("/activities", response=Outcome, operation_id="mind_activity_plan")
def plan_activity(request, data: ActivityIn):
    return _activities(request, action="plan", title=data.title, day=data.day, area=data.area)


@router.post("/activities/{key}/{action}", response=Outcome, operation_id="mind_activity_act")
def change_activity(request, key: str, action: Literal["done", "skipped", "remove"], data: ActivityDone):
    """How an activity went: pleasure and sense of achievement, 0 to 10. Not doing something is okay too."""
    return _activities(request, action=action, key=key, pleasure=data.pleasure, mastery=data.mastery)


@router.get("/stress", response=StressPage, operation_id="mind_stress")
def stress(request):
    from .stress_views import stress_data

    return stress_data(request.user)


@router.get("/calm", response=list[ExerciseCard], operation_id="mind_calm")
def calm(request):
    from .stress_views import exercises_data

    return exercises_data()


@router.get("/calm/{key}", response=ExerciseDetail, operation_id="mind_calm_exercise")
def exercise(request, key: str):
    from .stress_views import exercise_data

    found = exercise_data(key)
    if found is None:
        raise HttpError(404, "no such exercise")
    return found


@router.post("/calm/{key}", response=Outcome, operation_id="mind_calm_done")
def practised(request, key: str, data: PracticeIn):
    """An exercise was done; how tense before and after is optional and only the person's own measure."""
    from .stress_views import save_practice

    if not save_practice(request, key, _post({}, minutes=data.minutes, before=data.before, after=data.after)):
        raise HttpError(404, "no such exercise")
    return outcome(request)

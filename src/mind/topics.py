"""
Topics of mental health (ADR-0041): modules the person chooses, like the
data sources. Each topic brings its own questions for the diary; later also
tools and questionnaires. "Wellbeing" is the base and always on.

Questions are objects: a stable key, a version, the text, the kind of
answer and, for ratings, the value in the catalogue they become. An answer
stores the question's key, version, text and origin as asked, so questions
that change later, or that an assistant asks (ADR-0041: later, opt-in), stay
readable and attributable.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

MOMENT, DAY = "moment", "day"
SCALE, TEXT, LEVEL, YESNO = "scale", "text", "level", "yesno"
MAXIMUM = {SCALE: 100, LEVEL: 5, YESNO: 1}  # ratings: 0 to this
URGES = "mind_urges"  # data type of the sensitive questions: an area of its own (ADR-0042)


@dataclass(frozen=True)
class Question:
    key: str  # unique across topics: "<topic>.<name>"
    version: int
    text: object
    kind: str  # SCALE (0-100 slider), LEVEL (0-5), YESNO (0/1) or TEXT (goes into the encrypted note)
    when: str  # MOMENT or DAY
    low: object = ""  # anchors of a slider
    high: object = ""
    concept: str = ""  # the catalogue value a rating becomes
    label: object = ""  # short name in lists
    sensitive: bool = False  # urges and self-harm: stored and shared apart (area "mind_urges")
    # ADR-0144: asked only when no chosen theme narrows the block, or one of them names it (preset "questions")
    optional: bool = False


@dataclass(frozen=True)
class Topic:
    key: str
    name: object
    description: object
    always_on: bool = False
    questions: tuple = field(default_factory=tuple)
    consent: object = ""  # what the person confirms when switching it on
    pages: tuple = field(default_factory=tuple)  # (url name, label) of its own pages (ADR-0045)
    domain: str = "mind"  # the area its entries are shared with (ADR-0054: pain belongs to the body)

    @property
    def data_type(self) -> str:
        """The data type of its entries: one per topic, so that each can be
        shared on its own."""
        return f"mind_{self.key}"

    def asked(self, when: str) -> list[Question]:
        return [q for q in self.questions if q.when == when]


# Feelings to name, by the two dimensions of the ratings (pleasant or
# unpleasant, activated or calm): naming a feeling helps to regulate it
# (affect labelling, ADR-0041).
EMOTIONS = {
    "pleasant_active": (
        _("pleasant and activated"),
        {
            "joyful": _("joyful"),
            "excited": _("excited"),
            "proud": _("proud"),
            "curious": _("curious"),
            "confident": _("confident"),
        },
    ),
    "pleasant_calm": (
        _("pleasant and calm"),
        {
            "calm": _("calm"),
            "content": _("content"),
            "grateful": _("grateful"),
            "relieved": _("relieved"),
            "connected": _("connected"),
        },
    ),
    "unpleasant_active": (
        _("unpleasant and activated"),
        {
            "anxious": _("anxious"),
            "angry": _("angry"),
            "irritated": _("irritated"),
            "stressed": _("stressed"),
            "overwhelmed": _("overwhelmed"),
            "ashamed": _("ashamed"),
        },
    ),
    "unpleasant_calm": (
        _("unpleasant and calm"),
        {
            "sad": _("sad"),
            "lonely": _("lonely"),
            "tired": _("tired"),
            "bored": _("bored"),
            "empty": _("empty"),
            "disappointed": _("disappointed"),
        },
    ),
}
EMOTION_KEYS = {key for _group, words in EMOTIONS.values() for key in words}

# What was going on: for later comparisons ("mood by activity").
CONTEXT = {
    "work": _("work or studies"),
    "family": _("family"),
    "friends": _("friends"),
    "partner": _("partner"),
    "alone": _("alone"),
    "outdoors": _("outdoors"),
    "exercise": _("exercise"),
    "conflict": _("conflict"),
    "ill": _("ill or in pain"),
    "cycle": _("cycle"),
    "alcohol": _("alcohol"),
    "caffeine": _("caffeine"),
    "screens": _("a lot of screen time"),
    "deadlines": _("time pressure"),
    "money": _("money worries"),
    "care": _("caring for someone"),
}

WELLBEING = Topic(
    "general",
    _("Wellbeing"),
    _("Mood and energy whenever you like, a short look back in the evening, feelings, what was going on, and notes."),
    always_on=True,
    questions=(
        Question(
            "general.mood",
            1,
            _("How do you feel right now?"),
            SCALE,
            MOMENT,
            _("very bad"),
            _("very good"),
            "kindly:mind.mood",
            _("Mood"),
        ),
        Question(
            "general.energy",
            1,
            _("How much energy do you have?"),
            SCALE,
            MOMENT,
            _("exhausted"),
            _("full of energy"),
            "kindly:mind.energy",
            _("Energy"),
        ),
        # the urge to move, apart from inner tension (boredom with an urge to move fitted no slider)
        Question(
            "general.restless",
            1,
            _("How restless are you right now? (urge to move)"),
            SCALE,
            MOMENT,
            _("calm, happy to sit still"),
            _("can't sit still, have to move"),
            "kindly:mind.restless",
            _("Restlessness"),
        ),
        Question(
            "general.day",
            1,
            _("How was your day overall?"),
            SCALE,
            DAY,
            _("very bad"),
            _("very good"),
            "kindly:mind.day",
            _("Day"),
        ),
        Question(
            "general.rested",
            1,
            _("How rested did you wake up today?"),
            SCALE,
            DAY,
            _("not at all"),
            _("fully rested"),
            "kindly:mind.rested",
            _("Rested"),
        ),
        Question("general.good", 1, _("What was good for you today? (optional)"), TEXT, DAY, label=_("Good for me")),
    ),
)

TENSION = Topic(
    "tension",
    _("Tension and feelings"),
    _(
        "For times of high inner tension, as in skills training (DBT): tension 0-100 at any moment, your own skills "
        "for each level of tension and whether they helped, a weekly card for your therapy, urges in the evening "
        "review, a breathing exercise. Supports therapy, does not replace it."
    ),
    consent=_(
        "I know that this topic asks in the evening review about urges, including the urge to harm myself and "
        "thoughts of not wanting to live. Every answer is voluntary. Nobody reads along, not even a therapist "
        "with access: %(brand)s does not raise an alarm."
    ),
    pages=(("mind:skills", _("My skills")), ("mind:breathe", _("Breathing exercise"))),
    questions=(
        Question(
            "tension.tension",
            1,
            _("How tense are you right now?"),
            SCALE,
            MOMENT,
            _("relaxed"),
            _("unbearably tense"),
            "kindly:mind.tension",
            _("Tension"),
        ),
        Question(
            "tension.tension_max",
            1,
            _("How high was your tension at its highest today?"),
            SCALE,
            DAY,
            _("relaxed"),
            _("unbearably tense"),
            "kindly:mind.tension_max",
            _("Highest tension"),
        ),
        Question(
            "tension.urge_selfharm",
            1,
            _("Urge to harm yourself"),
            LEVEL,
            DAY,
            _("none"),
            _("very strong"),
            "kindly:mind.urge_selfharm",
            _("Urge to harm myself"),
            sensitive=True,
        ),
        # "none" in German depends on the word it belongs to: "keine Gedanken" (I18N-08)
        Question(
            "tension.urge_suicide",
            1,
            _("Thoughts of not wanting to live any more"),
            LEVEL,
            DAY,
            pgettext_lazy("scale end, thoughts", "none"),
            _("very strong"),
            "kindly:mind.urge_suicide",
            _("Thoughts of not wanting to live"),
            sensitive=True,
        ),
        Question(
            "tension.urge_substance",
            1,
            _("Urge for alcohol or drugs"),
            LEVEL,
            DAY,
            _("none"),
            _("very strong"),
            "kindly:mind.urge_substance",
            _("Urge for alcohol or drugs"),
            sensitive=True,
        ),
        Question(
            "tension.selfharm",
            1,
            _("Did you harm yourself today?"),
            YESNO,
            DAY,
            concept="kindly:mind.selfharm",
            label=_("Self-harm"),
            sensitive=True,
        ),
    ),
)

ACTIVATION = Topic(
    "activation",
    _("Drive and mood"),
    _(
        "For low mood and little drive: plan small, doable activities, note afterwards how much pleasure and sense of "
        "achievement they brought, and see what does you good. Behavioural activation is among the best-studied "
        "self-help methods for low mood. Supports therapy, does not replace it."
    ),
    pages=(("mind:activities", _("Activities")),),
)

PAIN = Topic(
    "pain",
    _("Pain and complaints"),
    _(
        "For pain that lasts or comes back, headaches and migraine, or a troubled stomach: how strong right now (a "
        "visual analogue scale), the worst of the day, how much it got in the way, and over weeks what goes with it. "
        "Useful for your doctor or physiotherapist."
    ),
    domain="body",
    questions=(
        Question(
            "pain.now",
            1,
            _("How strong is your pain right now?"),
            SCALE,
            MOMENT,
            _("no pain"),
            _("worst pain imaginable"),
            "kindly:body.pain",
            _("Pain"),
        ),
        Question(
            "pain.worst",
            1,
            _("How strong was your pain at its worst today?"),
            SCALE,
            DAY,
            _("no pain"),
            _("worst pain imaginable"),
            "kindly:body.pain_max",
            _("Worst pain of the day"),
        ),
        Question(
            "pain.interference",
            1,
            _("How much did pain get in the way of your day?"),
            SCALE,
            DAY,
            _("not at all"),
            _("completely"),
            "kindly:body.pain_interference",
            _("Pain got in the way"),
        ),
        Question(
            "pain.headache",
            1,
            _("Did you have a headache or migraine today?"),
            YESNO,
            DAY,
            concept="kindly:body.headache",
            label=_("Headache"),
        ),
        Question(
            "pain.stomach",
            1,
            _("Stomach or bowel complaints today"),
            LEVEL,
            DAY,
            _("none"),
            _("very strong"),
            "kindly:body.stomach",
            _("Stomach and bowel"),
        ),
    ),
)

STRESS = Topic(
    "stress",
    _("Stress and mindfulness"),
    _(
        "How stressed you feel, where stress comes from, short exercises from mindfulness and breathing, and over "
        "weeks what helps you. Mindfulness courses reduce felt stress in studies; short exercises help some people "
        "more than others, so %(brand)s shows what works for you."
    ),
    pages=(("mind:stress", _("My stress")), ("mind:calm", _("Exercises"))),
    questions=(
        Question(
            "stress.now",
            1,
            _("How stressed do you feel right now?"),
            SCALE,
            MOMENT,
            _("not at all"),
            _("extremely"),
            "kindly:mind.stress",
            _("Felt stress"),
        ),
        Question(
            "stress.day",
            1,
            _("How stressed were you today overall?"),
            SCALE,
            DAY,
            _("not at all"),
            _("extremely"),
            "kindly:mind.stress_day",
            _("Stress of the day"),
        ),
    ),
)


def defined() -> list[Topic]:
    """The entry blocks defined by a file (ADR-0143, core.definitions): their questions in the diary, each rating a
    value of its own in the catalogue (``kindly:def.<block>.<question>``)."""
    from core.definitions import of_type

    found = []
    for d in of_type("diary"):
        questions = tuple(
            Question(
                f"{d.key}.{q['key']}",
                q.get("version", 1),
                d.text("text", q),
                q["kind"],
                q["when"],
                d.text("low", q),
                d.text("high", q),
                concept_of(d.key, q["key"]),
                d.text("label", q),
                optional=q.get("optional", False),
            )
            for q in d.data["questions"]
        )
        found.append(
            Topic(
                d.key,
                d.text("name"),
                d.text("description"),
                questions=questions,
                domain=d.data.get("data_area", "body"),
            )
        )
    return found


def concept_of(block: str, question: str) -> str:
    return f"kindly:def.{block}.{question}"


TOPICS = {t.key: t for t in (WELLBEING, TENSION, ACTIVATION, PAIN, STRESS, *defined())}
QUESTIONS = {q.key: q for t in TOPICS.values() for q in t.questions}

# Life areas for activities (behavioural activation: what matters to the person).
LIFE_AREAS = {
    "relations": _("people and relationships"),
    "work": _("work, studies, household"),
    "health": _("body and health"),
    "joy": _("joy and leisure"),
    "meaning": _("values and meaning"),
}


def active(subject_id) -> list[Topic]:
    """The person's topics: the base and those they switched on."""
    from .models import MindSettings

    chosen = set(MindSettings.objects.filter(subject_id=subject_id).values_list("topics", flat=True).first() or [])
    return [t for t in TOPICS.values() if t.always_on or t.key in chosen]

"""
Validated questionnaires (ADR-0050), in their published wording. Their
validity depends on the exact text, so they keep the formal "Sie" of the
German versions and are not translated by kindly's i18n: each text exists
per language as published.

Licences (checked 2026-12-04, to be confirmed before commercial use):

* PHQ-9 and GAD-7 (Spitzer, Kroenke, Williams, Löwe; Pfizer): "No permission
  required to reproduce, translate, display or distribute." German: Löwe et
  al., PHQ-D.
* EPDS (Cox, Holden, Sagovsky 1987, Br J Psychiatry 150:782-786): may be
  reproduced without permission when the authors, title and source are
  cited. German: Bergant et al. 1998.
* MRS (Menopause Rating Scale; Heinemann, Potthoff, Schneider et al.,
  ZEG Berlin): free to use.

Not included because of their licences: WHO-5 (non-commercial only),
Insomnia Severity Index, Epworth Sleepiness Scale (licensed by Mapi).

Behind KINDLY_LICENSED_QUESTIONNAIRES (off; ADR-0134), because their licence is not clarified for kindly:

* ASRS-v1.1 part A (Kessler et al.; © New York University and Ronald C. Kessler, WHO): reproduction, also
  non-commercial, needs a permission from NYU Technology Opportunities and Ventures. German: the WHO translation.
* HIT-6 (© QualityMetric Inc. and the GlaxoSmithKline Group): licence from QualityMetric. The German wording is the
  one shown by Physiotutors, not the licensed German version; to be replaced by it.
* MIDAS (Stewart, Lipton et al., © Innovative Medical Research 1997): German wording of the Medical University of
  Vienna's form; permission to be asked.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from django.utils.translation import get_language


@dataclass(frozen=True)
class Item:
    key: str
    text: dict  # {"de": ..., "en": ...}
    options: tuple = ()  # ((value, {"de", "en"}), ...); empty: the instrument's options
    days: int = 0  # > 0: a number of days from 0 to this, typed in (MIDAS)


@dataclass(frozen=True)
class Instrument:
    key: str
    name: str
    title: dict
    intro: dict
    items: tuple
    options: tuple  # default answer options
    bands: tuple  # ((highest score, {"de", "en"}), ...)
    concept: str
    data_type: str
    group: str  # "mind" or "women"
    citation: str
    rci: int  # change in points that counts as clearly more than chance
    every_days: int  # usual interval
    safety: str = ""  # the key of an item about self-harm: answers > 0 show help
    subscales: dict = field(default_factory=dict)  # concept -> item keys
    scorer: Callable | None = None  # answers -> score; None: the sum of the answers
    top: int = 0  # the highest score when the scorer does not add up the answers
    unit: dict = field(default_factory=dict)  # what the score counts; empty: points
    licensed: bool = False  # behind KINDLY_LICENSED_QUESTIONNAIRES (ADR-0134)

    @property
    def maximum(self) -> int:
        if self.top:
            return self.top
        return sum(i.days or max(v for v, _ in (i.options or self.options)) for i in self.items)

    def score(self, answers: dict) -> int:
        return self.scorer(answers) if self.scorer else sum(answers.values())

    def band(self, score) -> str:
        for top, label in self.bands:
            if score <= top:
                return say(label)
        return say(self.bands[-1][1])


def _licensed_on() -> bool:
    from django.conf import settings

    return getattr(settings, "KINDLY_LICENSED_QUESTIONNAIRES", False)


def say(text: dict) -> str:
    language = (get_language() or "de")[:2]
    return text.get(language) or text.get("en") or next(iter(text.values()))


FREQUENCY = (
    (0, {"de": "Überhaupt nicht", "en": "Not at all"}),
    (1, {"de": "An einzelnen Tagen", "en": "Several days"}),
    (2, {"de": "An mehr als der Hälfte der Tage", "en": "More than half the days"}),
    (3, {"de": "Beinahe jeden Tag", "en": "Nearly every day"}),
)
TWO_WEEKS = {
    "de": "Wie oft fühlten Sie sich im Verlauf der letzten 2 Wochen durch die folgenden Beschwerden beeinträchtigt?",
    "en": "Over the last 2 weeks, how often have you been bothered by any of the following problems?",
}

PHQ9 = Instrument(
    "phq9",
    "PHQ-9",
    {"de": "Gesundheitsfragebogen für Patienten (PHQ-9)", "en": "Patient Health Questionnaire (PHQ-9)"},
    TWO_WEEKS,
    (
        Item(
            "1",
            {
                "de": "Wenig Interesse oder Freude an Ihren Tätigkeiten",
                "en": "Little interest or pleasure in doing things",
            },
        ),
        Item(
            "2",
            {
                "de": "Niedergeschlagenheit, Schwermut oder Hoffnungslosigkeit",
                "en": "Feeling down, depressed, or hopeless",
            },
        ),
        Item(
            "3",
            {
                "de": "Schwierigkeiten, ein- oder durchzuschlafen, oder vermehrter Schlaf",
                "en": "Trouble falling or staying asleep, or sleeping too much",
            },
        ),
        Item(
            "4", {"de": "Müdigkeit oder Gefühl, keine Energie zu haben", "en": "Feeling tired or having little energy"}
        ),
        Item(
            "5", {"de": "Verminderter Appetit oder übermäßiges Bedürfnis zu essen", "en": "Poor appetite or overeating"}
        ),
        Item(
            "6",
            {
                "de": "Schlechte Meinung von sich selbst; Gefühl, ein Versager zu sein oder die Familie enttäuscht zu haben",
                "en": "Feeling bad about yourself — or that you are a failure or have let yourself or your family down",
            },
        ),
        Item(
            "7",
            {
                "de": "Schwierigkeiten, sich auf etwas zu konzentrieren, z. B. beim Zeitunglesen oder Fernsehen",
                "en": "Trouble concentrating on things, such as reading the newspaper or watching television",
            },
        ),
        Item(
            "8",
            {
                "de": "Waren Ihre Bewegungen oder Ihre Sprache so verlangsamt, dass es auch anderen auffallen würde? "
                "Oder waren Sie im Gegenteil „zappelig“ oder ruhelos und hatten dadurch einen stärkeren "
                "Bewegungsdrang als sonst?",
                "en": "Moving or speaking so slowly that other people could have noticed? Or the opposite — being so "
                "fidgety or restless that you have been moving around a lot more than usual",
            },
        ),
        Item(
            "9",
            {
                "de": "Gedanken, dass Sie lieber tot wären oder sich Leid zufügen möchten",
                "en": "Thoughts that you would be better off dead or of hurting yourself in some way",
            },
        ),
    ),
    FREQUENCY,
    (
        (4, {"de": "minimal", "en": "minimal"}),
        (9, {"de": "leicht", "en": "mild"}),
        (14, {"de": "mittelgradig", "en": "moderate"}),
        (19, {"de": "ausgeprägt", "en": "moderately severe"}),
        (27, {"de": "schwer", "en": "severe"}),
    ),
    "kindly:q.phq9",
    "q_mind",
    "mind",
    "Kroenke K, Spitzer RL, Williams JB. J Gen Intern Med 2001;16:606-613. Deutsch: Löwe B et al., PHQ-D. "
    "© Pfizer Inc., ohne Genehmigung nutzbar.",
    5,
    14,
    safety="9",
)

GAD7 = Instrument(
    "gad7",
    "GAD-7",
    {"de": "GAD-7 (Fragebogen zu Ängstlichkeit)", "en": "GAD-7 (questionnaire on anxiety)"},
    TWO_WEEKS,
    (
        Item("1", {"de": "Nervosität, Ängstlichkeit oder Anspannung", "en": "Feeling nervous, anxious, or on edge"}),
        Item(
            "2",
            {
                "de": "Nicht in der Lage sein, Sorgen zu stoppen oder zu kontrollieren",
                "en": "Not being able to stop or control worrying",
            },
        ),
        Item(
            "3",
            {
                "de": "Übermäßige Sorgen bezüglich verschiedener Angelegenheiten",
                "en": "Worrying too much about different things",
            },
        ),
        Item("4", {"de": "Schwierigkeiten zu entspannen", "en": "Trouble relaxing"}),
        Item(
            "5",
            {
                "de": "So unruhig zu sein, dass es schwerfällt, still zu sitzen",
                "en": "Being so restless that it is hard to sit still",
            },
        ),
        Item("6", {"de": "Schnelle Verärgerung oder Gereiztheit", "en": "Becoming easily annoyed or irritable"}),
        Item(
            "7",
            {
                "de": "Gefühl der Angst, so als würde etwas Schlimmes passieren",
                "en": "Feeling afraid, as if something awful might happen",
            },
        ),
    ),
    FREQUENCY,
    (
        (4, {"de": "minimal", "en": "minimal"}),
        (9, {"de": "leicht", "en": "mild"}),
        (14, {"de": "mittelgradig", "en": "moderate"}),
        (21, {"de": "schwer", "en": "severe"}),
    ),
    "kindly:q.gad7",
    "q_mind",
    "mind",
    "Spitzer RL, Kroenke K, Williams JBW, Löwe B. Arch Intern Med 2006;166:1092-1097. © Pfizer Inc., ohne Genehmigung "
    "nutzbar.",
    4,
    14,
)


def _o(*pairs):
    return tuple((v, {"de": de, "en": en}) for v, de, en in pairs)


EPDS = Instrument(
    "epds",
    "EPDS",
    {"de": "Edinburgh-Postnatale-Depressions-Skala (EPDS)", "en": "Edinburgh Postnatal Depression Scale (EPDS)"},
    {
        "de": "Sie haben vor kurzem ein Kind bekommen. Bitte wählen Sie die Antwort, die am ehesten beschreibt, wie Sie "
        "sich in den letzten 7 Tagen gefühlt haben, nicht nur heute.",
        "en": "As you have recently had a baby, please choose the answer that comes closest to how you have felt in the "
        "past 7 days, not just how you feel today.",
    },
    (
        Item(
            "1",
            {
                "de": "Ich konnte lachen und das Leben von der sonnigen Seite sehen",
                "en": "I have been able to laugh and see the funny side of things",
            },
            _o(
                (0, "so wie ich es immer konnte", "As much as I always could"),
                (1, "nicht ganz so wie sonst immer", "Not quite so much now"),
                (2, "deutlich weniger als früher", "Definitely not so much now"),
                (3, "überhaupt nicht", "Not at all"),
            ),
        ),
        Item(
            "2",
            {
                "de": "Ich konnte mich so richtig auf etwas freuen",
                "en": "I have looked forward with enjoyment to things",
            },
            _o(
                (0, "so wie immer", "As much as I ever did"),
                (1, "etwas weniger als sonst", "Rather less than I used to"),
                (2, "deutlich weniger als früher", "Definitely less than I used to"),
                (3, "kaum", "Hardly at all"),
            ),
        ),
        Item(
            "3",
            {
                "de": "Ich habe mich unnötigerweise schuldig gefühlt, wenn etwas schief lief",
                "en": "I have blamed myself unnecessarily when things went wrong",
            },
            _o(
                (3, "ja, meistens", "Yes, most of the time"),
                (2, "ja, manchmal", "Yes, some of the time"),
                (1, "nein, nicht so oft", "Not very often"),
                (0, "nein, niemals", "No, never"),
            ),
        ),
        Item(
            "4",
            {
                "de": "Ich war ängstlich oder besorgt aus nichtigen Gründen",
                "en": "I have been anxious or worried for no good reason",
            },
            _o(
                (0, "nein, überhaupt nicht", "No, not at all"),
                (1, "selten", "Hardly ever"),
                (2, "ja, manchmal", "Yes, sometimes"),
                (3, "ja, häufig", "Yes, very often"),
            ),
        ),
        Item(
            "5",
            {
                "de": "Ich erschrak leicht bzw. reagierte panisch aus unerfindlichen Gründen",
                "en": "I have felt scared or panicky for no very good reason",
            },
            _o(
                (3, "ja, oft", "Yes, quite a lot"),
                (2, "ja, manchmal", "Yes, sometimes"),
                (1, "nein, nicht oft", "No, not much"),
                (0, "nein, überhaupt nicht", "No, not at all"),
            ),
        ),
        Item(
            "6",
            {"de": "Verschiedene Umstände überforderten mich", "en": "Things have been getting on top of me"},
            _o(
                (
                    3,
                    "ja, die meiste Zeit war ich nicht in der Lage, damit fertig zu werden",
                    "Yes, most of the time I haven't been able to cope at all",
                ),
                (
                    2,
                    "ja, manchmal konnte ich damit nicht fertig werden",
                    "Yes, sometimes I haven't been coping as well as usual",
                ),
                (
                    1,
                    "nein, die meiste Zeit konnte ich gut damit fertig werden",
                    "No, most of the time I have coped quite well",
                ),
                (0, "nein, ich wurde so gut wie immer damit fertig", "No, I have been coping as well as ever"),
            ),
        ),
        Item(
            "7",
            {
                "de": "Ich war so unglücklich, dass ich nur schlecht schlafen konnte",
                "en": "I have been so unhappy that I have had difficulty sleeping",
            },
            _o(
                (3, "ja, die meiste Zeit", "Yes, most of the time"),
                (2, "ja, manchmal", "Yes, sometimes"),
                (1, "nein, nicht sehr oft", "Not very often"),
                (0, "nein, überhaupt nicht", "No, not at all"),
            ),
        ),
        Item(
            "8",
            {"de": "Ich habe mich traurig und schlecht gefühlt", "en": "I have felt sad or miserable"},
            _o(
                (3, "ja, die meiste Zeit", "Yes, most of the time"),
                (2, "ja, manchmal", "Yes, quite often"),
                (1, "selten", "Not very often"),
                (0, "nein, überhaupt nicht", "No, not at all"),
            ),
        ),
        Item(
            "9",
            {
                "de": "Ich war so unglücklich, dass ich geweint habe",
                "en": "I have been so unhappy that I have been crying",
            },
            _o(
                (3, "ja, die ganze Zeit", "Yes, most of the time"),
                (2, "ja, manchmal", "Yes, quite often"),
                (1, "nur gelegentlich", "Only occasionally"),
                (0, "nein, niemals", "No, never"),
            ),
        ),
        Item(
            "10",
            {
                "de": "Mich überkam der Gedanke, mir selbst Schaden zuzufügen",
                "en": "The thought of harming myself has occurred to me",
            },
            _o(
                (3, "ja, ziemlich oft", "Yes, quite often"),
                (2, "manchmal", "Sometimes"),
                (1, "kaum", "Hardly ever"),
                (0, "niemals", "Never"),
            ),
        ),
    ),
    (),
    # bands as score and threshold, no diagnosis (test of 2026-12-07, R-08; ADR-0106)
    (
        (9, {"de": "unter dem üblichen Schwellenwert", "en": "below the usual threshold"}),
        (
            12,
            {
                "de": "über dem Schwellenwert 10: sprich es bei Hebamme oder Ärztin an",
                "en": "above the threshold of 10: mention it to your midwife or doctor",
            },
        ),
        (
            30,
            {
                "de": "über dem Schwellenwert 13: sprich es bald bei deiner Ärztin an",
                "en": "above the threshold of 13: talk to your doctor soon",
            },
        ),
    ),
    "kindly:q.epds",
    "q_mind",
    "women",
    "Cox JL, Holden JM, Sagovsky R. Detection of postnatal depression. Development of the 10-item Edinburgh Postnatal "
    "Depression Scale. Br J Psychiatry 1987;150:782-786. Deutsch: Bergant AM et al. 1998.",
    4,
    14,
    safety="10",
)

INTENSITY = (
    (0, {"de": "keine", "en": "none"}),
    (1, {"de": "leicht", "en": "mild"}),
    (2, {"de": "mittel", "en": "moderate"}),
    (3, {"de": "stark", "en": "severe"}),
    (4, {"de": "sehr stark", "en": "very severe"}),
)

MRS = Instrument(
    "mrs",
    "MRS",
    {"de": "Menopause Rating Scale (MRS)", "en": "Menopause Rating Scale (MRS)"},
    {
        "de": "Welche der folgenden Beschwerden haben Sie zurzeit, und wie stark sind sie?",
        "en": "Which of the following symptoms apply to you at this time, and how severe are they?",
    },
    (
        Item(
            "1",
            {
                "de": "Wallungen, Schwitzen (aufsteigende Hitze, Schweißausbrüche)",
                "en": "Hot flushes, sweating (episodes of sweating)",
            },
        ),
        Item(
            "2",
            {
                "de": "Herzbeschwerden (Herzklopfen, Herzrasen, Herzstolpern, Herzbeklemmungen)",
                "en": "Heart discomfort (unusual awareness of heart beat, heart skipping, heart racing, tightness)",
            },
        ),
        Item(
            "3",
            {
                "de": "Schlafstörungen (Einschlafstörungen, Durchschlafstörungen, zu frühes Aufwachen)",
                "en": "Sleep problems (difficulty in falling asleep, difficulty in sleeping through, waking up early)",
            },
        ),
        Item(
            "4",
            {
                "de": "Depressive Verstimmung (Mutlosigkeit, Traurigkeit, Weinerlichkeit, Antriebslosigkeit, Stimmungsschwankungen)",
                "en": "Depressive mood (feeling down, sad, on the verge of tears, lack of drive, mood swings)",
            },
        ),
        Item(
            "5",
            {
                "de": "Reizbarkeit (Nervosität, innere Anspannung, Aggressivität)",
                "en": "Irritability (feeling nervous, inner tension, feeling aggressive)",
            },
        ),
        Item(
            "6", {"de": "Ängstlichkeit (innere Unruhe, Panik)", "en": "Anxiety (inner restlessness, feeling panicky)"}
        ),
        Item(
            "7",
            {
                "de": "Körperliche und geistige Erschöpfung (allgemeine Leistungsminderung, Gedächtnisminderung, "
                "Konzentrationsschwäche, Vergesslichkeit)",
                "en": "Physical and mental exhaustion (general decrease in performance, impaired memory, decrease in "
                "concentration, forgetfulness)",
            },
        ),
        Item(
            "8",
            {
                "de": "Sexualprobleme (Veränderung des sexuellen Verlangens, der sexuellen Betätigung und Befriedigung)",
                "en": "Sexual problems (change in sexual desire, in sexual activity and satisfaction)",
            },
        ),
        Item(
            "9",
            {
                "de": "Harnwegsbeschwerden (Beschwerden beim Wasserlassen, häufiger Harndrang, unwillkürlicher Harnabgang)",
                "en": "Bladder problems (difficulty in urinating, increased need to urinate, bladder incontinence)",
            },
        ),
        Item(
            "10",
            {
                "de": "Trockenheit der Scheide (Trockenheitsgefühl oder Brennen der Scheide, Beschwerden beim Geschlechtsverkehr)",
                "en": "Dryness of vagina (sensation of dryness or burning in the vagina, difficulty with sexual intercourse)",
            },
        ),
        Item(
            "11",
            {
                "de": "Gelenk- und Muskelbeschwerden (Schmerzen im Bereich der Gelenke, rheumaähnliche Beschwerden)",
                "en": "Joint and muscular discomfort (pain in the joints, rheumatoid complaints)",
            },
        ),
    ),
    INTENSITY,
    (
        (4, {"de": "keine oder kaum Beschwerden", "en": "no or little complaints"}),
        (8, {"de": "leicht", "en": "mild"}),
        (15, {"de": "mittel", "en": "moderate"}),
        (44, {"de": "stark", "en": "severe"}),
    ),
    "kindly:q.mrs",
    "q_women",
    "women",
    "Heinemann LAJ, Potthoff P, Schneider HPG. Health Qual Life Outcomes 2003;1:28. Menopause Rating Scale, ZEG Berlin; "
    "frei nutzbar.",
    5,
    30,
    subscales={
        "kindly:q.mrs_somatic": ("1", "2", "3", "11"),
        "kindly:q.mrs_psychological": ("4", "5", "6", "7"),
        "kindly:q.mrs_urogenital": ("8", "9", "10"),
    },
)

# --- Behind KINDLY_LICENSED_QUESTIONNAIRES (ADR-0134) ----------------------------------------------------------
# ASRS, HIT-6 and MIDAS: their wording is not kindly's to give away, so they live in licensed.py, which the
# public tree leaves out (ADR-0193). Without the file kindly does not know them.
try:
    from .licensed import ASRS, HIT6, MIDAS  # noqa: E402

    LICENSED: tuple = (ASRS, HIT6, MIDAS)
except ImportError:
    LICENSED = ()

INSTRUMENTS = {i.key: i for i in (PHQ9, GAD7, EPDS, MRS, *LICENSED)}  # all known: earlier answers stay readable


def offered() -> dict:
    """The questionnaires that can be filled in: those with an unclear licence only behind the switch."""
    return {k: i for k, i in INSTRUMENTS.items() if not i.licensed or _licensed_on()}


URGES = "q_urges"
ITEMS = "q_items"  # the single answers: in no area, never shared  # the answer to a self-harm item, shared only with "urges" (ADR-0042)
SAFETY_CONCEPT = "kindly:q.selfharm_item"


def options(instrument, item):
    return item.options or instrument.options

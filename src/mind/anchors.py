"""
What a step on a slider feels like (judging is often hard). Every slider moves in steps of 5; for each step one to three short
everyday examples, shown under the slider as it moves.

Tension follows the tension scale of DBT (dialectical behaviour therapy):
below the person's own "medium" limit low tension, mindfulness and
pleasant activities work; between "medium" and "high" emotions are strong
but one can still think and choose; above "high" thinking narrows, urges
come, only the skills for high tension (strong sensory stimuli, movement)
help. The limits are the person's own (skills settings), 40 and 70 unless
changed. Other sliders are coloured from bad to good the same way.
"""

from __future__ import annotations

from django.utils.translation import pgettext_lazy

C = "slider example"  # own context: short words like "down" mean something else elsewhere

STEP = 5

MOOD = {
    0: (pgettext_lazy("slider example", "I can't go on"), pgettext_lazy("slider example", "everything feels hopeless")),
    5: (
        pgettext_lazy("slider example", "deeply desperate"),
        pgettext_lazy("slider example", "crying a lot, nothing helps"),
    ),
    10: (pgettext_lazy("slider example", "very low"), pgettext_lazy("slider example", "hardly able to get up")),
    15: (
        pgettext_lazy("slider example", "dark and heavy"),
        pgettext_lazy("slider example", "little interest in anything"),
    ),
    20: (
        pgettext_lazy("slider example", "sad most of the time"),
        pgettext_lazy("slider example", "pulling back from people"),
    ),
    25: (pgettext_lazy("slider example", "down"), pgettext_lazy("slider example", "small things feel big")),
    30: (
        pgettext_lazy("slider example", "gloomy"),
        pgettext_lazy("slider example", "getting through the day with effort"),
    ),
    35: (pgettext_lazy("slider example", "rather bad"), pgettext_lazy("slider example", "easily irritated or sad")),
    40: (pgettext_lazy("slider example", "a bit down"), pgettext_lazy("slider example", "not myself today")),
    45: (pgettext_lazy("slider example", "so-so, a little below normal"),),
    50: (
        pgettext_lazy("slider example", "neutral, neither good nor bad"),
        pgettext_lazy("slider example", "an ordinary day"),
    ),
    55: (pgettext_lazy("slider example", "okay"), pgettext_lazy("slider example", "a little above normal")),
    60: (pgettext_lazy("slider example", "quite good"), pgettext_lazy("slider example", "can enjoy small things")),
    65: (pgettext_lazy("slider example", "good"), pgettext_lazy("slider example", "looking forward to something")),
    70: (pgettext_lazy("slider example", "cheerful"), pgettext_lazy("slider example", "laughing easily")),
    75: (pgettext_lazy("slider example", "really good"), pgettext_lazy("slider example", "open to people and plans")),
    80: (pgettext_lazy("slider example", "very good"), pgettext_lazy("slider example", "light and confident")),
    85: (pgettext_lazy("slider example", "happy"), pgettext_lazy("slider example", "everything flows")),
    90: (pgettext_lazy("slider example", "very happy"), pgettext_lazy("slider example", "a great day")),
    95: (
        pgettext_lazy("slider example", "overjoyed"),
        pgettext_lazy("slider example", "one of the best days in a long time"),
    ),
    100: (pgettext_lazy("slider example", "the best I can imagine"),),
}

ENERGY = {
    0: (pgettext_lazy("slider example", "completely drained"), pgettext_lazy("slider example", "staying in bed")),
    5: (
        pgettext_lazy("slider example", "utterly exhausted"),
        pgettext_lazy("slider example", "even showering is too much"),
    ),
    10: (pgettext_lazy("slider example", "exhausted"), pgettext_lazy("slider example", "only the most necessary")),
    15: (
        pgettext_lazy("slider example", "very tired"),
        pgettext_lazy("slider example", "everything takes great effort"),
    ),
    20: (pgettext_lazy("slider example", "tired and heavy"), pgettext_lazy("slider example", "need long breaks")),
    25: (pgettext_lazy("slider example", "sluggish"), pgettext_lazy("slider example", "slow to get going")),
    30: (
        pgettext_lazy("slider example", "low on energy"),
        pgettext_lazy("slider example", "can do routine things, no more"),
    ),
    35: (pgettext_lazy("slider example", "a bit flat"), pgettext_lazy("slider example", "would rather rest")),
    40: (
        pgettext_lazy("slider example", "rather tired"),
        pgettext_lazy("slider example", "concentration fades quickly"),
    ),
    45: (pgettext_lazy("slider example", "slightly below normal"),),
    50: (
        pgettext_lazy("slider example", "normal energy"),
        pgettext_lazy("slider example", "an ordinary working day is fine"),
    ),
    55: (pgettext_lazy("slider example", "awake"), pgettext_lazy("slider example", "getting things done")),
    60: (pgettext_lazy("slider example", "fresh"), pgettext_lazy("slider example", "concentrating well")),
    65: (pgettext_lazy("slider example", "active"), pgettext_lazy("slider example", "in the mood to move")),
    70: (pgettext_lazy("slider example", "lively"), pgettext_lazy("slider example", "doing more than planned")),
    75: (
        pgettext_lazy("slider example", "energetic"),
        pgettext_lazy("slider example", "a long walk or workout feels easy"),
    ),
    80: (pgettext_lazy("slider example", "full of drive"),),
    85: (pgettext_lazy("slider example", "very energetic"), pgettext_lazy("slider example", "want to get going")),
    90: (pgettext_lazy("slider example", "bursting with energy"),),
    95: (
        pgettext_lazy("slider example", "almost too much energy"),
        pgettext_lazy("slider example", "energy that hardly finds an outlet"),
    ),
    100: (pgettext_lazy("slider example", "as much energy as ever"),),
}

TENSION = {
    0: (
        pgettext_lazy("slider example", "completely relaxed"),
        pgettext_lazy("slider example", "drifting off to sleep"),
    ),
    5: (pgettext_lazy("slider example", "deeply calm"), pgettext_lazy("slider example", "after a warm bath")),
    10: (
        pgettext_lazy("slider example", "very calm"),
        pgettext_lazy("slider example", "reading comfortably on the sofa"),
    ),
    15: (pgettext_lazy("slider example", "calm"), pgettext_lazy("slider example", "a quiet walk")),
    20: (pgettext_lazy("slider example", "relaxed"), pgettext_lazy("slider example", "chatting with a friend")),
    25: (pgettext_lazy("slider example", "slightly alert"), pgettext_lazy("slider example", "ordinary everyday tasks")),
    30: (
        pgettext_lazy("slider example", "a little tense"),
        pgettext_lazy("slider example", "waiting for a bus that is late"),
    ),
    35: (pgettext_lazy("slider example", "tense"), pgettext_lazy("slider example", "a lot to do, still in control")),
    40: (
        pgettext_lazy("slider example", "clearly tense"),
        pgettext_lazy("slider example", "an argument that bothers me"),
    ),
    # inner experience only; the urge to move has its own slider (RESTLESS, request, 2026-12-21
    45: (
        pgettext_lazy("slider example", "pressure building inside"),
        pgettext_lazy("slider example", "thoughts keep circling"),
    ),
    50: (
        pgettext_lazy("slider example", "strongly tense"),
        pgettext_lazy("slider example", "hard to concentrate"),
        pgettext_lazy("slider example", "body tight"),
    ),
    55: (
        pgettext_lazy("slider example", "strong inner pressure"),
        pgettext_lazy("slider example", "stomach or chest tight"),
    ),
    60: (
        pgettext_lazy("slider example", "under strong pressure"),
        pgettext_lazy("slider example", "anger or fear is high"),
    ),
    65: (
        pgettext_lazy("slider example", "close to boiling over"),
        pgettext_lazy("slider example", "snapping at others"),
    ),
    70: (
        pgettext_lazy("slider example", "high tension"),
        pgettext_lazy("slider example", "hard to think clearly"),
        pgettext_lazy("slider example", "first urges"),
    ),
    75: (pgettext_lazy("slider example", "very high tension"), pgettext_lazy("slider example", "emotions take over")),
    80: (
        pgettext_lazy("slider example", "extreme"),
        pgettext_lazy("slider example", "only wanting it to stop"),
        pgettext_lazy("slider example", "strong urges"),
    ),
    85: (
        pgettext_lazy("slider example", "almost unbearable"),
        pgettext_lazy("slider example", "hardly any clear thought"),
    ),
    90: (
        pgettext_lazy("slider example", "unbearable"),
        pgettext_lazy("slider example", "feeling numb or out of myself"),
    ),
    95: (
        pgettext_lazy("slider example", "at the limit"),
        pgettext_lazy("slider example", "only strong stimuli help: ice, sour, cold"),
    ),
    100: (pgettext_lazy("slider example", "the highest tension imaginable"),),
}

STRESS = {
    0: (pgettext_lazy("slider example", "no stress at all"), pgettext_lazy("slider example", "a free day")),
    5: (pgettext_lazy("slider example", "very relaxed"),),
    10: (pgettext_lazy("slider example", "calm"), pgettext_lazy("slider example", "plenty of time")),
    15: (pgettext_lazy("slider example", "easy-going"), pgettext_lazy("slider example", "things are under control")),
    20: (pgettext_lazy("slider example", "a little busy"),),
    25: (pgettext_lazy("slider example", "mildly stressed"), pgettext_lazy("slider example", "a few deadlines")),
    30: (pgettext_lazy("slider example", "somewhat stressed"), pgettext_lazy("slider example", "the day is full")),
    35: (pgettext_lazy("slider example", "noticeably busy"), pgettext_lazy("slider example", "little time for breaks")),
    40: (pgettext_lazy("slider example", "stressed"), pgettext_lazy("slider example", "interruptions annoy me")),
    45: (
        pgettext_lazy("slider example", "clearly stressed"),
        pgettext_lazy("slider example", "thinking about work in my free time"),
    ),
    50: (pgettext_lazy("slider example", "quite stressed"), pgettext_lazy("slider example", "feeling rushed")),
    55: (pgettext_lazy("slider example", "very busy"), pgettext_lazy("slider example", "skipping breaks or meals")),
    60: (pgettext_lazy("slider example", "strongly stressed"), pgettext_lazy("slider example", "sleep suffers")),
    65: (pgettext_lazy("slider example", "under pressure"), pgettext_lazy("slider example", "everything at once")),
    70: (
        pgettext_lazy("slider example", "heavily stressed"),
        pgettext_lazy("slider example", "headache or tight shoulders"),
    ),
    75: (pgettext_lazy("slider example", "overloaded"), pgettext_lazy("slider example", "can't switch off")),
    80: (
        pgettext_lazy("slider example", "very overloaded"),
        pgettext_lazy("slider example", "making mistakes from haste"),
    ),
    85: (pgettext_lazy("slider example", "close to my limit"),),
    90: (
        pgettext_lazy("slider example", "at my limit"),
        pgettext_lazy("slider example", "feeling it can't go on like this"),
    ),
    95: (pgettext_lazy("slider example", "completely overwhelmed"),),
    100: (pgettext_lazy("slider example", "the most stress I can imagine"),),
}

PAIN = {
    0: (pgettext_lazy("slider example", "no pain"),),
    5: (pgettext_lazy("slider example", "barely noticeable"),),
    10: (
        pgettext_lazy("slider example", "very mild"),
        pgettext_lazy("slider example", "only when I pay attention to it"),
    ),
    15: (pgettext_lazy("slider example", "mild"), pgettext_lazy("slider example", "doesn't disturb anything")),
    20: (pgettext_lazy("slider example", "noticeable"), pgettext_lazy("slider example", "forgotten when busy")),
    25: (pgettext_lazy("slider example", "mild but present"),),
    30: (pgettext_lazy("slider example", "uncomfortable"), pgettext_lazy("slider example", "I notice it often")),
    35: (pgettext_lazy("slider example", "bothersome"), pgettext_lazy("slider example", "some activities are harder")),
    40: (pgettext_lazy("slider example", "moderate"), pgettext_lazy("slider example", "I think about it regularly")),
    45: (pgettext_lazy("slider example", "clearly painful"), pgettext_lazy("slider example", "concentration suffers")),
    50: (
        pgettext_lazy("slider example", "moderate to strong"),
        pgettext_lazy("slider example", "I avoid certain movements"),
    ),
    55: (pgettext_lazy("slider example", "strong"), pgettext_lazy("slider example", "it is hard to ignore")),
    60: (
        pgettext_lazy("slider example", "quite strong"),
        pgettext_lazy("slider example", "I need a break or a painkiller"),
    ),
    65: (pgettext_lazy("slider example", "strong"), pgettext_lazy("slider example", "plans have to be changed")),
    70: (pgettext_lazy("slider example", "very strong"), pgettext_lazy("slider example", "hard to do normal things")),
    75: (pgettext_lazy("slider example", "very strong"), pgettext_lazy("slider example", "hard to sleep")),
    80: (pgettext_lazy("slider example", "severe"), pgettext_lazy("slider example", "I can only lie down or sit")),
    85: (pgettext_lazy("slider example", "very severe"),),
    90: (pgettext_lazy("slider example", "almost unbearable"),),
    95: (pgettext_lazy("slider example", "unbearable"), pgettext_lazy("slider example", "I need help now")),
    100: (pgettext_lazy("slider example", "the worst pain imaginable"),),
}

# question key -> (examples, colour scheme): "up" more is better, "down" more is worse, "zones" DBT tension
# the urge to move (request, 2026-12-21: apart from tension, which is what is felt inside
RESTLESS = {
    0: (
        pgettext_lazy("slider example", "completely still"),
        pgettext_lazy("slider example", "happy to lie or sit for a long time"),
    ),
    5: (pgettext_lazy("slider example", "very still"),),
    10: (
        pgettext_lazy("slider example", "calm"),
        pgettext_lazy("slider example", "reading or watching a film without fidgeting"),
    ),
    15: (pgettext_lazy("slider example", "at ease"),),
    20: (
        pgettext_lazy("slider example", "mostly calm"),
        pgettext_lazy("slider example", "shifting position now and then"),
    ),
    25: (pgettext_lazy("slider example", "a little fidgety"),),
    30: (
        pgettext_lazy("slider example", "slightly restless"),
        pgettext_lazy("slider example", "tapping a foot"),
    ),
    35: (
        pgettext_lazy("slider example", "fidgety"),
        pgettext_lazy("slider example", "getting up more often than needed"),
    ),
    40: (
        pgettext_lazy("slider example", "restless"),
        pgettext_lazy("slider example", "staying seated in a meeting is hard"),
    ),
    45: (
        pgettext_lazy("slider example", "clearly restless"),
        pgettext_lazy("slider example", "legs keep moving"),
    ),
    50: (
        pgettext_lazy("slider example", "very restless"),
        pgettext_lazy("slider example", "hard to sit still"),
    ),
    55: (
        pgettext_lazy("slider example", "pacing around"),
        pgettext_lazy("slider example", "starting things and dropping them"),
    ),
    60: (pgettext_lazy("slider example", "strong urge to move"),),
    65: (
        pgettext_lazy("slider example", "driven"),
        pgettext_lazy("slider example", "can only sit for a few minutes"),
    ),
    70: (
        pgettext_lazy("slider example", "very driven"),
        pgettext_lazy("slider example", "have to get up and move"),
    ),
    75: (pgettext_lazy("slider example", "restlessness hard to bear"),),
    80: (
        pgettext_lazy("slider example", "jittery all over"),
        pgettext_lazy("slider example", "can't stay in one place"),
    ),
    85: (pgettext_lazy("slider example", "extremely restless"),),
    90: (
        pgettext_lazy("slider example", "on the move all the time"),
        pgettext_lazy("slider example", "even lying down is impossible"),
    ),
    95: (pgettext_lazy("slider example", "almost unbearable restlessness"),),
    100: (pgettext_lazy("slider example", "the strongest restlessness imaginable"),),
}

SCALES = {
    "general.mood": (MOOD, "up"),
    "general.day": (MOOD, "up"),
    "general.energy": (ENERGY, "up"),
    "general.rested": (ENERGY, "up"),
    "general.restless": (RESTLESS, "neutral"),
    "tension.tension": (TENSION, "zones"),
    "tension.tension_max": (TENSION, "zones"),
    "stress.now": (STRESS, "down"),
    "stress.day": (STRESS, "down"),
    "pain.now": (PAIN, "down"),
    "pain.worst": (PAIN, "down"),
}


def describe(key: str) -> dict:
    """Examples per step (as text for the page) and the colour scheme."""
    examples, scheme = SCALES.get(key, ({}, "neutral"))
    return {
        "examples": {str(step): " · ".join(str(e) for e in texts) for step, texts in examples.items()},
        "scheme": scheme,
    }

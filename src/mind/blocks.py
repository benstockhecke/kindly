"""The modules (building blocks, ADR-0058) of this app, registered in
``AppConfig.ready()`` (ADR-0098). ``order`` places them in the list of all
modules."""

from django.utils.translation import gettext_lazy as _

from core.modules import Module, add_modules


def register() -> None:
    from core.definitions import of_type

    # entry blocks defined by a file (ADR-0143): their questions live in the diary
    add_modules(
        *(
            Module(
                d.key,
                d.text("name"),
                d.text("description"),
                d.data.get("area", "body"),
                d.data["icon"],
                requires=tuple(dict.fromkeys(("diary", *d.data.get("requires", [])))),
                order=d.data.get("order", 500),
                purpose=d.text("purpose"),
                version=d.version,
                source="definition",
                medical=d.data.get("medical", "no"),
                certificate=d.data.get("certificate", ""),
                presets=("questions",) if any(q.get("optional") for q in d.data["questions"]) else (),
            )
            for d in of_type("diary")
        )
    )
    add_modules(
        Module(
            "diary",
            _("Diary"),
            _("How you feel: mood, energy, feelings, a look back in the evening, notes only you read."),
            "psyche",
            "smile",
            url_names=(
                "mind:diary",
                "mind:moment",
                "mind:review",
                "mind:history",
                "mind:day",
                "mind:week",
                "mind:delete",
            ),
            order=10,
        ),
        Module(
            "skills",
            _("Skills"),
            _(
                "Tension at any moment, your skills for each level of tension, a "
                "breathing exercise, urges in the evening review."
            ),
            "psyche",
            "hand-heart",
            url_names=("mind:skills", "mind:breathe"),
            requires=("diary",),
            order=20,
        ),
        Module(
            "activities",
            _("Activities"),
            _(
                "Plan small, doable activities and note how much pleasure and "
                "sense of achievement they brought (behavioural activation)."
            ),
            "psyche",
            "sun",
            url_names=("mind:activities",),
            requires=("diary",),
            order=30,
        ),
        Module(
            "crisis",
            _("Crisis plan"),
            _("What helps you in a crisis and whom you can call: always one click away."),
            "psyche",
            "life-buoy",
            url_names=("mind:crisis",),
            order=40,
        ),
        Module(
            "early",
            _("Changes together"),
            _("%(brand)s points out when sleep, mood and tension change together; only to you."),
            "psyche",
            "triangle-alert",
            url_names=("mind:early_toggle",),
            requires=("diary",),
            order=50,
        ),
        Module(
            "stress",
            _("Stress"),
            _("How stressed you feel and where it comes from, felt and measured by the watch."),
            "psyche",
            "wind",
            url_names=("mind:stress",),
            requires=("diary",),
            data=("stress",),
            order=70,
        ),
        Module(
            "mindfulness",
            _("Mindfulness"),
            _("Short exercises from mindfulness and breathing, 2 to 10 minutes, and which of them calm you."),
            "psyche",
            "sun",
            url_names=("mind:calm", "mind:calm_exercise"),
            order=80,
        ),
        Module(
            "pain",
            _("Pain"),
            _("Pain now and at its worst, how much it got in the way, headache, stomach."),
            "body",
            "bandage",
            requires=("diary",),
            order=90,
        ),
    )

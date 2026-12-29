"""The person's diary settings (ADR-0042), created on first use."""

from __future__ import annotations

from .models import MindSettings
from .skills import DEFAULT_LIMITS, defaults


def get(subject_id) -> MindSettings:
    found = MindSettings.objects.filter(subject_id=subject_id).first()
    if found is None:
        found = MindSettings.objects.create(
            subject_id=subject_id, topics=[], zones=dict(DEFAULT_LIMITS), skills=defaults(), crisis={}
        )
    return found


# Topics of the diary that are modules of their own (ADR-0058).
TOPIC_OF_MODULE = {"skills": "tension", "activities": "activation", "pain": "pain", "stress": "stress"}


def _defined() -> None:
    """Entry blocks by definition (ADR-0143): the block and its topic share the key."""
    from .topics import defined

    TOPIC_OF_MODULE.update({t.key: t.key for t in defined()})


_defined()


def follow_modules(subject_id, on: set[str]) -> None:
    """core.modules.modules_changed: the diary's topics and the early warning
    hints follow the person's modules."""
    settings = get(subject_id)
    settings.topics = [topic for module, topic in TOPIC_OF_MODULE.items() if module in on]
    settings.early_hints = "early" in on
    settings.save(update_fields=["topics", "early_hints", "updated_at"])

"""Encrypting chat and memory with the note key (ADR-0041, ADR-0083)."""

from __future__ import annotations

from core import notes


def seal(obj, data: dict) -> dict:
    return notes.encrypt(data, subject_id=obj.subject_id, ref=f"assistant:{type(obj).__name__}:{obj.uid}")


def unseal(obj) -> dict:
    if not obj.box:
        return {}
    return notes.decrypt(obj.box, subject_id=obj.subject_id, ref=f"assistant:{type(obj).__name__}:{obj.uid}")

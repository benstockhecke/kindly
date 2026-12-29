"""
Events lower apps send and higher apps listen to (ADR-0098).

``data_changed``: a person's data changed (an import, an entry, a deletion,
a new order of sources). Sent with ``subject_id`` and ``by_person`` (the
person changed what counts and waits for it). The analyses listen
(analysis.apps).
"""

from django.dispatch import Signal

data_changed = Signal()


def changed(subject_id, by_person: bool = False) -> None:
    data_changed.send(sender=None, subject_id=subject_id, by_person=by_person)

"""
What interests each role first (ADR-0035): a thin layer over the register of the roles (sharing/roles.py,
ADR-0157), for the callers that only need the focus. Only an order: what is visible is still decided by the
share alone.
"""

from __future__ import annotations

from .roles import DIA, OF_RELATION, REGISTER, SYS, key_for, view_of  # noqa: F401  # noqa: F401  (blood pressure, used by callers)

# key -> (name, what the role looks at, in order; laboratory values: all (True), none (False) or these)
PROFILES = {k: (v.view_name, list(v.focus), v.with_lab) for k, v in REGISTER.items()}


def profile_key(share, viewer=None) -> str:
    """A professional's own profession first; a relative account the relatives' view; else the relation."""
    return key_for(viewer, share)


def profile(key: str):
    view = view_of(key)
    return view.view_name, list(view.focus), view.with_lab

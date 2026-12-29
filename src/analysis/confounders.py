"""
Confounders, once for all methods (ADR-0165, layer 3).

Illness moves many values at once (resting pulse up, HRV down, sleep longer, fewer steps) and would make them look
connected: in the review of 2026-12-12 two values moved only by illness were reported as connected in 35-57 % of
runs. Days of a phase of being ill (ADR-0164) and the days around it are therefore left out: from 3 days before
(values change before the symptoms) to 7 days after (Mishra et al. 2020; Natarajan et al. 2020; Radin et al. 2021).

Later confounders (cycle phase, travel, change of clock time) belong here too.
"""

from __future__ import annotations

SICK = "obs:kindly:illness.sick"
ILLNESS = "obs:kindly:illness."  # the symptom groups: only on days of being ill, nothing to compare outside them
BEFORE, AFTER = 3, 7


def ill_days(frame):
    """A boolean Series on the frame's days: ill, or within BEFORE / AFTER days of it."""
    import pandas as pd

    if SICK not in frame:
        return pd.Series(False, index=frame.index)
    sick = (frame[SICK] > 0).fillna(False)
    if not sick.any():
        return sick
    # a day counts when a day of being ill lies within AFTER days before it or BEFORE days after it
    window = sick.rolling(AFTER + 1, min_periods=1).max().astype(bool)
    ahead = sick[::-1].rolling(BEFORE + 1, min_periods=1).max()[::-1].astype(bool)
    return window | ahead


def without_illness(frame):
    """The frame without the days of being ill and around them, and without the illness values themselves."""
    mask = ill_days(frame)
    kept = frame[[c for c in frame.columns if not c.startswith(ILLNESS)]]
    if not mask.any():
        return kept
    kept = kept.copy()
    kept.loc[mask] = float("nan")
    return kept


# --- The menstrual cycle ------------------------------------------------------------------------------------------
#
# In the luteal phase, about the 14 days before the next period, resting pulse and body temperature lie higher and HRV
# somewhat lower (Shilaih et al. 2017: pulse +2 to +4 beats; Goodale et al. 2019; Alzueta et al. 2022; sleep not
# changed). Without taking it into account, a normal cycle looks like "outside the usual range", and two values that
# both follow the cycle look connected.

BLEEDING = "obs:kindly:women.bleeding"
LUTEAL_DAYS = 14
MIN_CYCLES = 3


def luteal(frame):
    """1.0 on the LUTEAL_DAYS before each period start of a cycle of 21 to 40 days, 0.0 on the other days of such
    cycles, missing outside them; None without at least MIN_CYCLES such cycles."""
    import pandas as pd

    from .timing import period_starts

    if BLEEDING not in frame:
        return None
    starts = period_starts(frame[BLEEDING])
    cycles = [(a, b) for a, b in zip(starts, starts[1:]) if 21 <= (b - a).days <= 40]
    if len(cycles) < MIN_CYCLES:
        return None
    phase = pd.Series(float("nan"), index=frame.index)
    for first, following in cycles:
        inside = (frame.index >= pd.Timestamp(first)) & (frame.index < pd.Timestamp(following))
        phase[inside] = 0.0
        late = (frame.index >= pd.Timestamp(following) - pd.Timedelta(days=LUTEAL_DAYS)) & (
            frame.index < pd.Timestamp(following)
        )
        phase[late] = 1.0
    return phase


def cycle_controls(frame) -> dict:
    """The cycle as a control variable for the model core ({} without enough cycles). Days outside the known
    cycles count as not luteal, so that no day is lost."""
    phase = luteal(frame)
    return {} if phase is None else {"luteal": phase.fillna(0.0)}

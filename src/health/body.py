"""
Values computed from own body measurements (ADR-0039). Pure functions.

* Waist-to-height ratio: waist / height. Detects cardiometabolic risk
  factors better than BMI and waist alone (meta-analysis of more than
  300,000 adults, Ashwell et al. 2012); 0.5 is the usual mark. kindly only
  shows the value, it does not judge it.
* Body fat from circumferences, the US Navy's equations (Hodgdon & Beckett
  1984, metric form): standard error about 3.5 percentage points against
  underwater weighing, a little more against DXA; tends to underestimate.
  It needs only a tape measure, and circumferences measured by oneself are
  repeatable (ICC 0.97 waist, 0.84 neck: Barrios et al. 2016), unlike
  skinfolds at sites one cannot see. There is one equation for men and one
  for women; the person chooses which one is used (kindly stores no sex).
* Body fat from three skinfolds (Jackson & Pollock 1978 for men, Jackson,
  Pollock & Ward 1980 for women; body density turned into percent with
  Siri's equation): usually 3-5 percentage points from the reference, more
  for people with much body fat. It depends a lot on hitting the same site
  every time (ADR-0040): kindly calculates it because the person asked for
  it, and says how much the sites matter.
"""

from __future__ import annotations

import math

NAVY_FORMULAS = ("male", "female")


def waist_height(waist_cm: float | None, height_cm: float | None) -> float | None:
    if not waist_cm or not height_cm:
        return None
    return round(waist_cm / height_cm, 3)


def navy_body_fat(
    formula: str, *, height_cm: float | None, waist_cm: float | None, neck_cm: float | None, hip_cm: float | None = None
) -> float | None:
    """Percent body fat, or None when a measurement is missing or the
    measurements do not fit the equation (e.g. neck not smaller than waist)."""
    if not height_cm or not waist_cm or not neck_cm or formula not in NAVY_FORMULAS:
        return None
    if formula == "male":
        span = waist_cm - neck_cm
        if span <= 0:
            return None
        density = 1.0324 - 0.19077 * math.log10(span) + 0.15456 * math.log10(height_cm)
    else:
        if not hip_cm:
            return None
        span = waist_cm + hip_cm - neck_cm
        if span <= 0:
            return None
        density = 1.29579 - 0.35004 * math.log10(span) + 0.22100 * math.log10(height_cm)
    fat = 495 / density - 450
    return round(fat, 1) if 2 <= fat <= 75 else None


# The three sites of the Jackson-Pollock equations (mm).
CALIPER_SITES = {"male": ("chest", "abdomen", "thigh"), "female": ("triceps", "suprailiac", "thigh")}


def skinfold_body_fat(formula: str, *, age: int | None, folds: dict) -> float | None:
    """Percent body fat from the three skinfolds of the formula ({site: mm}),
    or None when a site or the age is missing."""
    sites = CALIPER_SITES.get(formula)
    if not sites or not age or not all(folds.get(site) for site in sites):
        return None
    total = sum(folds[site] for site in sites)
    if formula == "male":
        density = 1.10938 - 0.0008267 * total + 0.0000016 * total**2 - 0.0002574 * age
    else:
        density = 1.0994921 - 0.0009929 * total + 0.0000023 * total**2 - 0.0001392 * age
    fat = 495 / density - 450
    return round(fat, 1) if 2 <= fat <= 75 else None

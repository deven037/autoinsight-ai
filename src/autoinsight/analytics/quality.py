"""Quality KPIs: First Pass Yield, defect rate, PPM, scrap rate, rework rate.

Tests: tests/unit/test_quality.py

Conventions (same as kpis.py and reliability.py):
    * Rates are FRACTIONS between 0 and 1. PPM is the one exception: it is
      "parts per million", a number between 0 and 1,000,000.
    * Do NOT round inside these functions.
    * Invalid input raises ``ValueError`` with a message that names the bad
      argument and its value.
    * An undefined result returns ``None``. Here that means a denominator of 0
      (nothing inspected or produced that day): there is no rate to report.

Design: four of these functions are the same shape, "part / whole", with
the same checks:
    * both counts must be >= 0
    * the part can't be bigger than the whole
    * whole == 0 returns None
The checks live ONCE, in the private helper ``_rate``, and the public
functions call it, so a bug is fixed in one place. (The leading underscore
means "for use inside this module only".)

Formulas (docs/01_requirements_analysis.md, section 4.3):
    First Pass Yield = Units passing first inspection without rework / Units inspected
    Defect rate      = Defective units / Units inspected
    PPM defective    = Defect rate x 1,000,000
    Scrap rate       = Scrapped units / Total units produced
    Rework rate      = Reworked units / Total units produced
"""

from __future__ import annotations

PPM_FACTOR = 1_000_000


def _rate(part: int, whole: int, part_name: str, whole_name: str) -> float | None:
    """Return ``part / whole`` after validating both counts.

    The ``*_name`` arguments are only used to build clear error messages,
    e.g. "defective_units (120) cannot exceed units_inspected (100)".

    Returns:
        A fraction between 0 and 1, or ``None`` if ``whole`` is 0.

    Raises:
        ValueError: If either count is negative, or part > whole.
    """
    if part < 0:
        raise ValueError(f"{part_name} must be >= 0, got {part}")
    if whole < 0:
        raise ValueError(f"{whole_name} must be >= 0, got {whole}")
    if part > whole:
        raise ValueError(f"{part_name} ({part}) cannot exceed {whole_name} ({whole})")
    if whole == 0:
        return None
    return part / whole


def calculate_fpy(passed_first_time: int, units_inspected: int) -> float | None:
    """Return First Pass Yield: the share of units that were right first time.

    A unit that failed inspection, was reworked and then passed does NOT count
    as passed first time. That's what makes FPY stricter than "final yield".

    Example:
        >>> calculate_fpy(1880, 2000)
        0.94
    """
    return _rate(passed_first_time, units_inspected, "passed_first_time", "units_inspected")


def calculate_defect_rate(defective_units: int, units_inspected: int) -> float | None:
    """Return the share of inspected units found defective.

    Example:
        >>> calculate_defect_rate(120, 2000)
        0.06
    """
    return _rate(defective_units, units_inspected, "defective_units", "units_inspected")


def calculate_ppm(defective_units: int, units_inspected: int) -> float | None:
    """Return defective parts per million.

    Reuses ``calculate_defect_rate``, so it returns ``None`` when nothing
    was inspected.

    Example:
        >>> calculate_ppm(120, 2000)
        60000.0
    """
    defect_rate = calculate_defect_rate(defective_units, units_inspected)
    if defect_rate is None:
        return None
    return defect_rate * PPM_FACTOR


def calculate_scrap_rate(scrapped_units: int, total_produced: int) -> float | None:
    """Return the share of produced units that were thrown away.

    Example:
        >>> calculate_scrap_rate(30, 2000)
        0.015
    """
    return _rate(scrapped_units, total_produced, "scrapped_units", "total_produced")


def calculate_rework_rate(reworked_units: int, total_produced: int) -> float | None:
    """Return the share of produced units that needed rework.

    Example:
        >>> calculate_rework_rate(90, 2000)
        0.045
    """
    return _rate(reworked_units, total_produced, "reworked_units", "total_produced")

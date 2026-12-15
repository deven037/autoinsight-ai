"""Maintenance reliability KPIs: MTBF, MTTR and inherent availability.

Tests: tests/unit/test_reliability.py

Conventions (same as kpis.py):
    * Times are in MINUTES. Convert to hours only when displaying.
    * Do NOT round inside these functions.
    * Invalid input raises ``ValueError`` with a message that says what is
      wrong. Never return a made-up number for bad data.
    * NEW here: when a KPI is genuinely undefined (not wrong, just not
      calculable), return ``None``. Example: MTBF with zero failures. That is
      good news, not bad data, so it must not raise, and it must not return 0
      (0 would mean "fails constantly", the opposite of the truth).

Formulas (docs/01_requirements_analysis.md, section 4.1):
    MTBF                 = Total operating time / Number of failures
    MTTR                 = Total repair time / Number of repairs
    Inherent availability = MTBF / (MTBF + MTTR)

"Operating time" means time the machine was actually running. It does NOT
include the time spent being repaired.
"""

from __future__ import annotations

from collections.abc import Sequence


def calculate_mtbf(operating_time_min: float, failure_count: int) -> float | None:
    """Return Mean Time Between Failures, in minutes.

    Args:
        operating_time_min: Total time the machine was running in the period,
            in minutes. Must be > 0.
        failure_count: Number of failures in the period. Must be >= 0.

    Returns:
        MTBF in minutes, or ``None`` if there were no failures (MTBF is
        undefined: we can't say how long it runs between failures when it
        never failed).

    Raises:
        ValueError: If operating time is not positive or failure_count is
            negative.

    Example:
        >>> calculate_mtbf(7200, 4)
        1800.0
    """
    if operating_time_min <= 0:
        raise ValueError(f"operating_time_min must be > 0, got {operating_time_min}")

    if failure_count < 0:
        raise ValueError(f"failure_count must be >= 0, got {failure_count}")

    if failure_count == 0:
        return None

    return operating_time_min / failure_count


def calculate_mttr(repair_times_min: Sequence[float]) -> float | None:
    """Return Mean Time To Repair, in minutes.

    This one takes a LIST of repair durations, one per repair event, because
    that is what maintenance records look like.

    Args:
        repair_times_min: Duration of each repair, in minutes. Each must be
            > 0 (a repair that took no time isn't a repair; it's a data error).

    Returns:
        MTTR in minutes, or ``None`` if the list is empty (no repairs, so
        nothing to average).

    Raises:
        ValueError: If any repair time is zero or negative. The message should
            say which value and its position in the list.

    Example:
        >>> calculate_mttr([45, 120, 30, 85])
        70.0
    """
    if not repair_times_min:
        return None

    for i, repair_time in enumerate(repair_times_min):
        if repair_time <= 0:
            raise ValueError(f"Repair time at index {i} must be positive, got {repair_time}")

    return sum(repair_times_min) / len(repair_times_min)


def calculate_inherent_availability(mtbf_min: float, mttr_min: float) -> float:
    """Return inherent availability: the share of time a machine is able to run,
    considering only failures and repairs.

    Shows how MTBF and MTTR connect to the Availability factor of OEE.

    Args:
        mtbf_min: MTBF in minutes. Must be > 0.
        mttr_min: MTTR in minutes. Must be >= 0.

    Returns:
        A fraction between 0 and 1.

    Raises:
        ValueError: If mtbf_min is not positive or mttr_min is negative.

    Example:
        >>> calculate_inherent_availability(1800, 70)   # 1800 / 1870
        0.9625668449197861
    """

    if mtbf_min <= 0:
        raise ValueError(f"mtbf_min must be > 0, got {mtbf_min}")

    elif mttr_min < 0:
        raise ValueError(f"mttr_min must be >= 0, got {mttr_min}")

    else:
        return mtbf_min / (mtbf_min + mttr_min)

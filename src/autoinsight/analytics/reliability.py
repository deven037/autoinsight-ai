"""Maintenance reliability and downtime KPIs.

MTBF, MTTR and inherent availability, plus downtime %, unplanned downtime
share and machine utilisation.

Tests: tests/unit/test_reliability.py and tests/unit/test_downtime.py

Conventions (same as kpis.py):
    * Times are in MINUTES. Convert to hours only when displaying.
    * Do NOT round inside these functions.
    * Invalid input raises ``ValueError`` with a message that says what is
      wrong. Never return a made-up number for bad data.
    * NEW here: when a KPI is genuinely undefined (not wrong, just not
      calculable), return ``None``. Example: MTBF with zero failures. That is
      good news, not bad data, so it must not raise, and it must not return 0
      (0 would mean "fails constantly", the opposite of the truth).

Formulas (docs/01_requirements_analysis.md, section 4.2):
    MTBF                      = Total operating time / Number of failures
    MTTR                      = Total repair time / Number of repairs
    Inherent availability     = MTBF / (MTBF + MTTR)
    Downtime %                = Downtime / Planned production time
    Unplanned downtime share  = Unplanned downtime / Total downtime
    Machine utilisation       = Run time / Calendar time

"Operating time" means time the machine was actually running. It does NOT
include the time spent being repaired.
"""

from __future__ import annotations

from collections.abc import Sequence

from autoinsight.analytics.ratios import checked_rate  # noqa: F401  (you'll use it)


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


# ===========================================================================
# DOWNTIME KPIs: YOUR TASK
# Replace each ``raise NotImplementedError`` below. Run the tests with:
#     .\.venv\Scripts\python.exe -m pytest tests/unit/test_downtime.py -v
#
# All three are "part / whole", so each should be a call to ``checked_rate``
# (analytics/ratios.py) with the right names. That gives you the checks
# (no negatives, part <= whole, whole == 0 -> None) for free.
#
# The new idea is about DENOMINATORS, not code. Three different "wholes":
#   * Planned production time: the time we INTENDED to run (shifts).
#   * Total downtime: all stopped time inside the planned time.
#   * Calendar time: every minute in the period, 24/7, planned or not.
# Using the wrong one is the most common KPI mistake in real reports.
# ===========================================================================

def calculate_downtime_pct(downtime_min: float, planned_time_min: float) -> float | None:
    """Return the share of planned production time lost to stops.

    The mirror image of availability: downtime % = 1 - availability.

    Returns:
        A fraction between 0 and 1, or ``None`` if planned time is 0
        (nothing was planned, so nothing could be lost).

    Example:
        >>> calculate_downtime_pct(360, 4800)
        0.075
    """
    raise NotImplementedError("Your implementation goes here")


def calculate_unplanned_downtime_share(
    unplanned_downtime_min: float, total_downtime_min: float
) -> float | None:
    """Return the share of downtime that was unplanned (breakdowns).

    Planned downtime is things like changeovers and scheduled maintenance.
    A high unplanned share means maintenance is reactive ("fix it when it
    breaks"), which is what predictive maintenance (Module 5) aims to reduce.

    Returns:
        A fraction between 0 and 1, or ``None`` if there was no downtime at all.

    Example:
        >>> calculate_unplanned_downtime_share(270, 360)
        0.75
    """
    raise NotImplementedError("Your implementation goes here")


def calculate_machine_utilisation(run_time_min: float, calendar_time_min: float) -> float | None:
    """Return the share of ALL time (24/7) the machine was actually running.

    Unlike availability, this counts nights, weekends and unplanned shifts as
    unused time. It answers "do we need another machine?", not "is this
    machine reliable?".

    Returns:
        A fraction between 0 and 1, or ``None`` if calendar time is 0.

    Example:
        One week = 7 x 24 x 60 = 10,080 min; ran 4,440 min:
        >>> calculate_machine_utilisation(4440, 10080)
        0.44047619047619047
    """
    raise NotImplementedError("Your implementation goes here")

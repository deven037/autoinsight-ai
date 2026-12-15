"""Manufacturing KPI calculations: OEE and its three factors.

Tests: tests/unit/test_kpis.py

Conventions used by every function in this module:
    * Times are in MINUTES. Ideal cycle time is MINUTES PER UNIT.
    * Results are FRACTIONS between 0 and 1 (0.9, not 90). Convert to a
      percentage only when displaying. That way 0.9 * 0.9 = 0.81 works
      directly, with no "/ 100" scattered through the code.
    * Do NOT round inside these functions. Keep full precision and round
      only when displaying (rounding early causes small errors that add up).
    * Invalid input raises ``ValueError`` with a message that says what is
      wrong. Never return a made-up number for bad data.

Formulas (docs/01_requirements_analysis.md, section 4.1):
    Run Time     = Planned Production Time - Downtime
    Availability = Run Time / Planned Production Time
    Performance  = (Ideal Cycle Time * Total Count) / Run Time
    Quality      = Good Count / Total Count
    OEE          = Availability * Performance * Quality
"""

from __future__ import annotations


def calculate_availability(planned_time_min: float, downtime_min: float) -> float:
    """Return availability: the share of planned time the equipment actually ran.

    Args:
        planned_time_min: Planned production time, in minutes. Must be > 0.
        downtime_min: Stopped time during the planned period, in minutes.
            Must be >= 0 and no more than ``planned_time_min``.

    Returns:
        A fraction between 0 and 1.

    Raises:
        ValueError: If planned time is not positive, downtime is negative,
            or downtime is greater than planned time.

    Example:
        >>> calculate_availability(480, 48)
        0.9
    """
    if planned_time_min <= 0:
        raise ValueError(f"planned_time_min must be > 0, got {planned_time_min}")
    if downtime_min < 0:
        raise ValueError(f"downtime_min must be >= 0, got {downtime_min}")
    if downtime_min > planned_time_min:
        raise ValueError(
            f"downtime_min ({downtime_min}) cannot exceed planned_time_min ({planned_time_min})"
        )

    run_time = planned_time_min - downtime_min
    return run_time / planned_time_min


def calculate_performance(
    ideal_cycle_time_min: float, total_count: int, run_time_min: float
) -> float:
    """Return performance: actual speed compared with the ideal speed.

    Args:
        ideal_cycle_time_min: Fastest possible time to make one unit, in
            minutes per unit. Must be > 0.
        total_count: All units produced, good and bad. Must be >= 0.
        run_time_min: Time the equipment actually ran, in minutes. Must be > 0.

    Returns:
        A fraction between 0 and 1.

    Raises:
        ValueError: If any input is out of range, or if the result is above 1.
            Above 1 means "faster than the fastest possible", so the ideal
            cycle time or the count must be wrong. Reject it; don't cap it.
    """
    if ideal_cycle_time_min <= 0:
        raise ValueError(f"ideal_cycle_time_min must be > 0, got {ideal_cycle_time_min}")
    if total_count < 0:
        raise ValueError(f"total_count must be >= 0, got {total_count}")
    if run_time_min <= 0:
        raise ValueError(f"run_time_min must be > 0, got {run_time_min}")

    performance = (ideal_cycle_time_min * total_count) / run_time_min
    if performance > 1:
        raise ValueError(
            f"performance is {performance:.4f} (> 1): {total_count} units at "
            f"{ideal_cycle_time_min} min each cannot fit in {run_time_min} min. "
            "Check the ideal cycle time or the count."
        )
    return performance


def calculate_quality(good_count: int, total_count: int) -> float:
    """Return quality: the share of produced units that were good.

    Args:
        good_count: Units that passed quality first time. Must be >= 0.
        total_count: All units produced. Must be > 0.

    Returns:
        A fraction between 0 and 1.

    Raises:
        ValueError: If counts are negative, total is zero, or good_count is
            greater than total_count.
    """
    if good_count < 0:
        raise ValueError(f"good_count must be >= 0, got {good_count}")
    if total_count <= 0:
        raise ValueError(f"total_count must be > 0, got {total_count}")
    if good_count > total_count:
        raise ValueError(
            f"good_count ({good_count}) cannot exceed total_count ({total_count})"
        )

    return good_count / total_count


def calculate_oee(
    planned_time_min: float,
    downtime_min: float,
    ideal_cycle_time_min: float,
    total_count: int,
    good_count: int,
) -> float:
    """Return Overall Equipment Effectiveness (OEE).

    Build it from the three functions above. Don't repeat their formulas
    or their checks here.

    Special cases (defined business rules, so tests can check them):
        * If run time is 0 (down for the whole planned period), return 0.0.
          The line made nothing useful, so OEE is 0, not an error.
        * If total_count is 0 but the line ran, return 0.0 for the same reason.

    Returns:
        A fraction between 0 and 1.

    Raises:
        ValueError: For any invalid input (passed on from the factor functions).

    Example:
        480 min planned, 48 min down, 0.5 min ideal cycle, 776 made, 737 good:
        Availability 0.9 × Performance 0.898148... × Quality 0.949742...
        = 0.767708...
    """
    # Validate the times first, so bad data raises instead of hitting a special case.
    availability = calculate_availability(planned_time_min, downtime_min)

    run_time = planned_time_min - downtime_min
    if run_time == 0:
        return 0.0  # Down for the whole planned period.

    performance = calculate_performance(ideal_cycle_time_min, total_count, run_time)

    if total_count == 0:
        return 0.0  # Ran, but produced nothing.

    quality = calculate_quality(good_count, total_count)

    return availability * performance * quality

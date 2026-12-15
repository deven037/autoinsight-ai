"""Acceptance tests for autoinsight.analytics.kpis.

These tests are the SPECIFICATION: when they all pass, your functions do what
the project needs. The expected values were calculated by hand (shown in
comments) so you can check the arithmetic yourself.

Floating-point note: 0.1 + 0.2 is not exactly 0.3 in a computer, so decimals
are compared with ``pytest.approx`` instead of ``==``.

At the bottom there's a section for tests YOU write.
"""

import pytest

from autoinsight.analytics.kpis import (
    calculate_availability,
    calculate_oee,
    calculate_performance,
    calculate_quality,
)

# ---------------------------------------------------------------------------
# One shift on one line, used by several tests.
#   Planned production time = 480 min (8 h)
#   Downtime                =  48 min  -> Run time = 432 min
#   Ideal cycle time        = 0.5 min per unit
#   Total produced          = 776 units
#   Good units              = 737 units
# ---------------------------------------------------------------------------
PLANNED = 480
DOWNTIME = 48
RUN_TIME = 432
IDEAL_CYCLE = 0.5
TOTAL = 776
GOOD = 737


# ----------------------------- Happy path ---------------------------------

def test_availability_example():
    # 432 / 480 = 0.9
    assert calculate_availability(PLANNED, DOWNTIME) == pytest.approx(0.9)


def test_performance_example():
    # (0.5 * 776) / 432 = 388 / 432 = 0.898148...
    assert calculate_performance(IDEAL_CYCLE, TOTAL, RUN_TIME) == pytest.approx(388 / 432)


def test_quality_example():
    # 737 / 776 = 0.949742...
    assert calculate_quality(GOOD, TOTAL) == pytest.approx(737 / 776)


def test_oee_example():
    # 0.9 * 0.898148... * 0.949742... = 0.767708...
    assert calculate_oee(PLANNED, DOWNTIME, IDEAL_CYCLE, TOTAL, GOOD) == pytest.approx(
        0.767708, abs=1e-6
    )


def test_oee_matches_cross_check_formula():
    """Validation rule from docs/01: OEE = (Good x Ideal cycle) / Planned time.

    Two independent routes to the same answer: if they disagree, there's a bug.
    """
    cross_check = (GOOD * IDEAL_CYCLE) / PLANNED  # 368.5 / 480
    assert calculate_oee(PLANNED, DOWNTIME, IDEAL_CYCLE, TOTAL, GOOD) == pytest.approx(cross_check)


def test_perfect_shift_gives_oee_of_one():
    # No downtime, running at ideal speed, no defects: 960 units in 480 min.
    assert calculate_oee(480, 0, 0.5, 960, 960) == pytest.approx(1.0)


# --------------------------- Business rules -------------------------------

def test_oee_is_zero_when_down_all_shift():
    assert calculate_oee(480, 480, 0.5, 0, 0) == 0.0


def test_oee_is_zero_when_ran_but_produced_nothing():
    assert calculate_oee(480, 30, 0.5, 0, 0) == 0.0


# ---------------------------- Invalid input -------------------------------

def test_availability_rejects_downtime_longer_than_planned():
    with pytest.raises(ValueError):
        calculate_availability(480, 500)


def test_availability_rejects_zero_planned_time():
    with pytest.raises(ValueError):
        calculate_availability(0, 0)


def test_performance_above_one_is_rejected_not_capped():
    # 1000 units x 0.5 min = 500 min of ideal work in only 432 min: impossible.
    with pytest.raises(ValueError):
        calculate_performance(0.5, 1000, 432)


def test_quality_rejects_more_good_than_total():
    with pytest.raises(ValueError):
        calculate_quality(800, 776)


# ===========================================================================
# YOUR TESTS
# Add at least 4 tests of your own below. Ideas to think about:
#   * Negative inputs (downtime, counts, cycle time)
#   * Zero total count passed straight to calculate_quality
#   * Zero run time passed straight to calculate_performance
#   * A second worked example from your ChatGPT lessons. Calculate the
#     expected value BY HAND first, then write the test.
#   * Boundaries: downtime exactly equal to planned time, good == total
# ===========================================================================

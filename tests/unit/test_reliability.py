"""Acceptance tests for autoinsight.analytics.reliability.

These tests are the SPECIFICATION. Expected values were calculated by hand
(shown in comments). At the bottom there's a section for tests YOU write.
"""

import pytest

from autoinsight.analytics.reliability import (
    calculate_inherent_availability,
    calculate_mtbf,
    calculate_mttr,
)

# ---------------------------------------------------------------------------
# One machine over one period, used by several tests.
#   Operating time = 7,200 min (5 days x 24 h x 60 min)
#   Failures       = 4
#   Repair times   = 45, 120, 30, 85 min  -> total 280 min
# ---------------------------------------------------------------------------
OPERATING = 7200
FAILURES = 4
REPAIRS = [45, 120, 30, 85]


# ----------------------------- Happy path ---------------------------------

def test_mtbf_example():
    # 7200 / 4 = 1800 min (30 h)
    assert calculate_mtbf(OPERATING, FAILURES) == pytest.approx(1800)


def test_mttr_example():
    # (45 + 120 + 30 + 85) / 4 = 280 / 4 = 70 min
    assert calculate_mttr(REPAIRS) == pytest.approx(70)


def test_mttr_keeps_full_precision():
    # (10 + 20 + 25) / 3 = 18.333... Rounding to 18.3 would fail this test.
    assert calculate_mttr([10, 20, 25]) == pytest.approx(55 / 3)


def test_mttr_accepts_a_tuple_as_well_as_a_list():
    assert calculate_mttr((45, 120, 30, 85)) == pytest.approx(70)


def test_inherent_availability_example():
    # 1800 / (1800 + 70) = 0.962566...
    assert calculate_inherent_availability(1800, 70) == pytest.approx(1800 / 1870)


def test_inherent_availability_from_mtbf_and_mttr_functions():
    """The three functions work together: results from the first two feed the third."""
    mtbf = calculate_mtbf(OPERATING, FAILURES)
    mttr = calculate_mttr(REPAIRS)
    # Total operating time / (operating time + total repair time) = 7200 / 7480
    assert calculate_inherent_availability(mtbf, mttr) == pytest.approx(7200 / 7480)


def test_inherent_availability_is_one_when_repairs_are_instant():
    assert calculate_inherent_availability(1800, 0) == pytest.approx(1.0)


# --------------------------- Business rules -------------------------------

def test_mtbf_is_none_when_no_failures():
    # Never failed: MTBF is undefined. Not an error, and NOT 0.
    assert calculate_mtbf(7200, 0) is None


def test_mttr_is_none_when_no_repairs():
    assert calculate_mttr([]) is None


# ---------------------------- Invalid input -------------------------------

def test_mtbf_rejects_zero_operating_time():
    with pytest.raises(ValueError):
        calculate_mtbf(0, 3)


def test_mtbf_rejects_negative_failure_count():
    with pytest.raises(ValueError):
        calculate_mtbf(7200, -1)


def test_mttr_rejects_negative_repair_time():
    with pytest.raises(ValueError):
        calculate_mttr([45, -10, 30])


def test_mttr_rejects_zero_repair_time():
    with pytest.raises(ValueError):
        calculate_mttr([45, 0, 30])


def test_mttr_error_message_points_at_the_bad_value():
    # The message must mention the bad value, so someone can find it in the data.
    with pytest.raises(ValueError, match="-10"):
        calculate_mttr([45, -10, 30])


def test_inherent_availability_rejects_zero_mtbf():
    with pytest.raises(ValueError):
        calculate_inherent_availability(0, 70)


# ===========================================================================
# YOUR TESTS
# Add at least 4 tests of your own below. Ideas:
#   * A second worked example from your ChatGPT lessons, calculated BY HAND
#   * MTTR with a single repair
#   * Negative MTTR passed to calculate_inherent_availability
#   * MTBF with 1 failure (MTBF equals the operating time)
#   * Does a machine with a better MTBF always have a better availability?
#     Try two examples and see.
# ===========================================================================

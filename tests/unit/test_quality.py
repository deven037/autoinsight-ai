"""Acceptance tests for autoinsight.analytics.quality.

These tests are the SPECIFICATION. Expected values were calculated by hand
(shown in comments). At the bottom there's a section for tests YOU write.
"""

import pytest

from autoinsight.analytics.quality import (
    calculate_defect_rate,
    calculate_fpy,
    calculate_ppm,
    calculate_rework_rate,
    calculate_scrap_rate,
)

# ---------------------------------------------------------------------------
# One day on one line, used by several tests. Every unit made is inspected.
#   Produced and inspected     = 2,000 units
#   Passed first inspection    = 1,880
#   Failed first inspection    =   120  (the defective units)
#     of which reworked, then passed = 90
#     of which scrapped              = 30
# ---------------------------------------------------------------------------
PRODUCED = 2000
INSPECTED = 2000
PASSED_FIRST = 1880
DEFECTIVE = 120
REWORKED = 90
SCRAPPED = 30


# ----------------------------- Happy path ---------------------------------

def test_fpy_example():
    # 1880 / 2000 = 0.94
    assert calculate_fpy(PASSED_FIRST, INSPECTED) == pytest.approx(0.94)


def test_defect_rate_example():
    # 120 / 2000 = 0.06
    assert calculate_defect_rate(DEFECTIVE, INSPECTED) == pytest.approx(0.06)


def test_ppm_example():
    # 0.06 x 1,000,000 = 60,000
    assert calculate_ppm(DEFECTIVE, INSPECTED) == pytest.approx(60_000)


def test_ppm_keeps_full_precision():
    # 7 / 3000 x 1,000,000 = 2,333.333... Rounding early would fail this.
    assert calculate_ppm(7, 3000) == pytest.approx(7_000_000 / 3000)


def test_scrap_rate_example():
    # 30 / 2000 = 0.015
    assert calculate_scrap_rate(SCRAPPED, PRODUCED) == pytest.approx(0.015)


def test_rework_rate_example():
    # 90 / 2000 = 0.045
    assert calculate_rework_rate(REWORKED, PRODUCED) == pytest.approx(0.045)


# ------------------------ How the KPIs relate -----------------------------
# These check your understanding as much as your code.

def test_fpy_and_defect_rate_add_up_to_one():
    # Every inspected unit either passed first time or was found defective.
    total = calculate_fpy(PASSED_FIRST, INSPECTED) + calculate_defect_rate(DEFECTIVE, INSPECTED)
    assert total == pytest.approx(1.0)


def test_scrap_plus_rework_equals_defect_rate():
    # Every defective unit was either reworked or scrapped (and all units were inspected).
    scrap = calculate_scrap_rate(SCRAPPED, PRODUCED)
    rework = calculate_rework_rate(REWORKED, PRODUCED)
    assert scrap + rework == pytest.approx(calculate_defect_rate(DEFECTIVE, INSPECTED))


# --------------------------- Business rules -------------------------------

@pytest.mark.parametrize(
    "func", [calculate_fpy, calculate_defect_rate, calculate_ppm,
             calculate_scrap_rate, calculate_rework_rate]
)
def test_nothing_inspected_or_produced_returns_none(func):
    # No units that day: there's no rate. Not an error, and NOT 0.
    assert func(0, 0) is None


def test_perfect_day():
    assert calculate_fpy(500, 500) == pytest.approx(1.0)
    assert calculate_ppm(0, 500) == 0


# ---------------------------- Invalid input -------------------------------

@pytest.mark.parametrize(
    "func", [calculate_fpy, calculate_defect_rate, calculate_ppm,
             calculate_scrap_rate, calculate_rework_rate]
)
def test_part_bigger_than_whole_is_rejected(func):
    with pytest.raises(ValueError):
        func(2100, 2000)


@pytest.mark.parametrize(
    "func", [calculate_fpy, calculate_defect_rate, calculate_ppm,
             calculate_scrap_rate, calculate_rework_rate]
)
def test_negative_count_is_rejected(func):
    with pytest.raises(ValueError):
        func(-5, 2000)
    with pytest.raises(ValueError):
        func(5, -2000)


def test_error_message_names_the_argument():
    # Thanks to _rate's name arguments, the message says WHICH count is wrong.
    with pytest.raises(ValueError, match="scrapped_units"):
        calculate_scrap_rate(2100, 2000)


# ===========================================================================
# YOUR TESTS
# Add at least 4 tests of your own below. Ideas:
#   * A second worked example from your ChatGPT lessons, calculated BY HAND
#   * A day where some units were never inspected: does
#     test_fpy_and_defect_rate_add_up_to_one still make sense?
#   * Error message for calculate_ppm names "defective_units"
#   * One defect in a million units: what PPM do you expect?
# ===========================================================================

def test_second_worked_example():
    # 5,000 inspected, 4,850 right first time, 150 defective:
    # 100 reworked, 50 scrapped.
    #   FPY    = 4850 / 5000 = 0.97
    #   Defect = 150 / 5000  = 0.03  -> PPM 30,000
    #   Scrap  = 50 / 5000   = 0.01
    #   Rework = 100 / 5000  = 0.02
    assert calculate_fpy(4850, 5000) == pytest.approx(0.97)
    assert calculate_ppm(150, 5000) == pytest.approx(30_000)
    assert calculate_scrap_rate(50, 5000) == pytest.approx(0.01)
    assert calculate_rework_rate(100, 5000) == pytest.approx(0.02)


def test_one_defect_in_a_million_is_one_ppm():
    assert calculate_ppm(1, 1_000_000) == pytest.approx(1.0)


def test_ppm_error_message_names_defective_units():
    with pytest.raises(ValueError, match="defective_units"):
        calculate_ppm(2100, 2000)


def test_fpy_and_defect_rate_need_not_add_to_one_if_not_all_inspected():
    # Sampling: 2,000 made, only 200 inspected; 190 passed first time,
    # 10 defective. Rates are over INSPECTED units, so they still add to 1
    # when both use the same denominator...
    assert calculate_fpy(190, 200) + calculate_defect_rate(10, 200) == pytest.approx(1.0)
    # ...but mixing denominators (defects over everything produced) breaks it:
    # 0.95 + 10/2000 = 0.955. Always divide by the units actually inspected.
    assert calculate_fpy(190, 200) + calculate_defect_rate(10, 2000) == pytest.approx(0.955)

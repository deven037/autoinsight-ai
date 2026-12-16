"""Acceptance tests for autoinsight.analytics.supply_chain.

These tests are the SPECIFICATION. Expected values were calculated by hand
(shown in comments). At the bottom there's a section for tests YOU write.
"""

from datetime import date

import pytest

from autoinsight.analytics.supply_chain import (
    Delivery,
    calculate_average_inventory,
    calculate_days_of_inventory,
    calculate_inventory_turnover,
    calculate_otif,
    calculate_supplier_ppm,
    is_in_full,
    is_on_time,
)

# ---------------------------------------------------------------------------
# Five deliveries from one supplier in March 2026.
#   #  promised  delivered  ordered  delivered  on time?  in full?
#   0  02 Mar    02 Mar       100      100       yes       yes    -> OTIF
#   1  05 Mar    07 Mar       200      200       no        yes
#   2  09 Mar    08 Mar       150      140       yes       no
#   3  12 Mar    14 Mar        80       60       no        no
#   4  16 Mar    16 Mar       120      125       yes       yes    -> OTIF
# On time 3/5 = 0.6, in full 3/5 = 0.6, OTIF 2/5 = 0.4
# ---------------------------------------------------------------------------
DELIVERIES = [
    Delivery(date(2026, 3, 2), date(2026, 3, 2), 100, 100),
    Delivery(date(2026, 3, 5), date(2026, 3, 7), 200, 200),
    Delivery(date(2026, 3, 9), date(2026, 3, 8), 150, 140),
    Delivery(date(2026, 3, 12), date(2026, 3, 14), 80, 60),
    Delivery(date(2026, 3, 16), date(2026, 3, 16), 120, 125),
]


# ------------------------------- OTIF -------------------------------------

def test_on_time_flags():
    assert [is_on_time(d) for d in DELIVERIES] == [True, False, True, False, True]


def test_in_full_flags():
    assert [is_in_full(d) for d in DELIVERIES] == [True, True, False, False, True]


def test_early_delivery_is_on_time():
    assert is_on_time(DELIVERIES[2])  # promised 9 Mar, arrived 8 Mar


def test_over_delivery_is_in_full():
    assert is_in_full(DELIVERIES[4])  # ordered 120, got 125


def test_otif_example():
    # 2 / 5 = 0.4
    assert calculate_otif(DELIVERIES) == pytest.approx(0.4)


def test_otif_is_not_on_time_rate_times_in_full_rate():
    """A common reporting mistake: OTIF is counted per delivery, not multiplied.

    0.6 x 0.6 = 0.36, but the true OTIF is 0.4, because failures overlap
    (delivery 3 was both late and short).
    """
    on_time_rate = sum(is_on_time(d) for d in DELIVERIES) / len(DELIVERIES)
    in_full_rate = sum(is_in_full(d) for d in DELIVERIES) / len(DELIVERIES)
    assert on_time_rate * in_full_rate == pytest.approx(0.36)
    assert calculate_otif(DELIVERIES) != pytest.approx(on_time_rate * in_full_rate)


def test_otif_accepts_a_tuple():
    assert calculate_otif(tuple(DELIVERIES)) == pytest.approx(0.4)


def test_otif_is_none_for_no_deliveries():
    assert calculate_otif([]) is None


def test_otif_rejects_zero_quantity_ordered_with_index():
    bad = [*DELIVERIES[:3], Delivery(date(2026, 3, 20), date(2026, 3, 20), 0, 0)]
    with pytest.raises(ValueError, match=r"deliveries\[3\]"):
        calculate_otif(bad)


def test_otif_rejects_negative_quantity_delivered():
    bad = [Delivery(date(2026, 3, 20), date(2026, 3, 20), 50, -5)]
    with pytest.raises(ValueError, match="quantity_delivered"):
        calculate_otif(bad)


# ---------------------------- Supplier PPM --------------------------------

def test_supplier_ppm_example():
    # 18 / 12,000 x 1,000,000 = 1,500
    assert calculate_supplier_ppm(18, 12_000) == pytest.approx(1_500)


def test_supplier_ppm_is_none_when_nothing_received():
    assert calculate_supplier_ppm(0, 0) is None


def test_supplier_ppm_rejects_more_rejected_than_received():
    with pytest.raises(ValueError, match="rejected_units"):
        calculate_supplier_ppm(13_000, 12_000)


# ------------------------------ Inventory ---------------------------------
# One year: opening stock 50,000, closing 30,000, materials used 240,000.

def test_average_inventory_example():
    # (50,000 + 30,000) / 2 = 40,000
    assert calculate_average_inventory(50_000, 30_000) == pytest.approx(40_000)


def test_inventory_turnover_example():
    # 240,000 / 40,000 = 6 times a year
    assert calculate_inventory_turnover(240_000, 40_000) == pytest.approx(6.0)


def test_inventory_turnover_above_one_is_allowed():
    # Turnover is NOT a fraction; values above 1 are normal.
    assert calculate_inventory_turnover(1_000_000, 50_000) == pytest.approx(20.0)


def test_days_of_inventory_keeps_full_precision():
    # Daily use = 240,000 / 365 = 657.534...; 30,000 / 657.534... = 45.625 days
    assert calculate_days_of_inventory(30_000, 240_000 / 365) == pytest.approx(45.625)


def test_turnover_and_days_of_inventory_agree():
    """Two views of the same thing: 6 turns a year is about 365 / 6 = 60.8 days of cover
    (using average inventory as the stock on hand)."""
    turnover = calculate_inventory_turnover(240_000, 40_000)
    days = calculate_days_of_inventory(40_000, 240_000 / 365)
    assert days == pytest.approx(365 / turnover)


def test_turnover_is_none_when_no_inventory_held():
    assert calculate_inventory_turnover(0, 0) is None


def test_days_of_inventory_is_none_when_nothing_consumed():
    assert calculate_days_of_inventory(30_000, 0) is None


@pytest.mark.parametrize(
    ("func", "args"),
    [
        (calculate_average_inventory, (-1, 30_000)),
        (calculate_average_inventory, (50_000, -1)),
        (calculate_inventory_turnover, (-1, 40_000)),
        (calculate_inventory_turnover, (240_000, -1)),
        (calculate_days_of_inventory, (-1, 1_000)),
        (calculate_days_of_inventory, (30_000, -1)),
    ],
)
def test_negative_inventory_values_are_rejected(func, args):
    with pytest.raises(ValueError):
        func(*args)


# ===========================================================================
# YOUR TESTS
# Add at least 4 tests of your own below. Ideas:
#   * A delivery that arrived exactly on the promised date with the exact
#     quantity (the boundary case for both rules)
#   * OTIF of a list where every delivery was late: what should it be?
#   * A second turnover example from your ChatGPT lessons, calculated BY HAND
#   * Does halving the average inventory double the turnover? Test it.
# ===========================================================================

def test_exact_date_and_exact_quantity_is_otif():
    # Boundary for both rules: same day, same quantity.
    on_the_dot = Delivery(date(2026, 4, 1), date(2026, 4, 1), 50, 50)
    assert is_on_time(on_the_dot)
    assert is_in_full(on_the_dot)
    assert calculate_otif([on_the_dot]) == pytest.approx(1.0)


def test_otif_is_zero_when_every_delivery_is_late():
    # Zero (not None): there were deliveries, and none hit the target.
    late = [
        Delivery(date(2026, 4, 1), date(2026, 4, 2), 50, 50),
        Delivery(date(2026, 4, 5), date(2026, 4, 9), 70, 70),
    ]
    assert calculate_otif(late) == 0.0


def test_second_turnover_example():
    # Opening 80,000, closing 120,000 -> average 100,000.
    # Materials used 450,000 -> turnover 4.5 times a year.
    average = calculate_average_inventory(80_000, 120_000)
    assert average == pytest.approx(100_000)
    assert calculate_inventory_turnover(450_000, average) == pytest.approx(4.5)


def test_halving_average_inventory_doubles_turnover():
    # Same consumption, half the stock held -> twice as many turns.
    assert calculate_inventory_turnover(240_000, 20_000) == pytest.approx(
        2 * calculate_inventory_turnover(240_000, 40_000)
    )

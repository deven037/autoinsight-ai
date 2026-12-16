"""Acceptance tests for the downtime KPIs in autoinsight.analytics.reliability.

These tests are the SPECIFICATION. Expected values were calculated by hand
(shown in comments). At the bottom there's a section for tests YOU write.
"""

import pytest

from autoinsight.analytics.kpis import calculate_availability
from autoinsight.analytics.reliability import (
    calculate_downtime_pct,
    calculate_machine_utilisation,
    calculate_unplanned_downtime_share,
)

# ---------------------------------------------------------------------------
# One machine, one week.
#   Calendar time     = 7 days x 24 h x 60 = 10,080 min
#   Planned time      = 2 shifts x 8 h x 5 days = 4,800 min
#   Downtime          =   360 min
#     unplanned (breakdowns)             = 270 min
#     planned   (changeovers, servicing) =  90 min
#   Run time          = 4,800 - 360 = 4,440 min
# ---------------------------------------------------------------------------
CALENDAR = 10_080
PLANNED = 4_800
DOWNTIME = 360
UNPLANNED = 270
RUN_TIME = 4_440


# ----------------------------- Happy path ---------------------------------

def test_downtime_pct_example():
    # 360 / 4,800 = 0.075
    assert calculate_downtime_pct(DOWNTIME, PLANNED) == pytest.approx(0.075)


def test_unplanned_share_example():
    # 270 / 360 = 0.75
    assert calculate_unplanned_downtime_share(UNPLANNED, DOWNTIME) == pytest.approx(0.75)


def test_utilisation_example():
    # 4,440 / 10,080 = 0.440476...  (keep full precision)
    assert calculate_machine_utilisation(RUN_TIME, CALENDAR) == pytest.approx(4440 / 10080)


# ---------------------- How the KPIs relate (denominators) -----------------

def test_downtime_pct_and_availability_add_up_to_one():
    # Same denominator (planned time), so lost + used = everything planned.
    total = calculate_downtime_pct(DOWNTIME, PLANNED) + calculate_availability(PLANNED, DOWNTIME)
    assert total == pytest.approx(1.0)


def test_utilisation_is_much_lower_than_availability():
    """Same run time, different denominator.

    Availability 0.925 says the machine is reliable when we plan to use it.
    Utilisation 0.44 says it sits idle most of the week, so there's spare
    capacity (add a shift before buying a machine).
    """
    availability = calculate_availability(PLANNED, DOWNTIME)
    utilisation = calculate_machine_utilisation(RUN_TIME, CALENDAR)
    assert availability == pytest.approx(0.925)
    assert utilisation < availability


def test_unplanned_share_is_a_share_of_downtime_not_of_planned_time():
    # 270 / 360 = 0.75, NOT 270 / 4,800 = 0.05625. The wrong denominator
    # would make reactive maintenance look like a tiny problem.
    share = calculate_unplanned_downtime_share(UNPLANNED, DOWNTIME)
    assert share == pytest.approx(0.75)
    assert share != pytest.approx(UNPLANNED / PLANNED)


# --------------------------- Business rules -------------------------------

def test_nothing_planned_gives_none():
    assert calculate_downtime_pct(0, 0) is None


def test_no_downtime_at_all_gives_none_for_unplanned_share():
    # No stops: the share of stops that were unplanned is undefined.
    assert calculate_unplanned_downtime_share(0, 0) is None


def test_zero_calendar_time_gives_none():
    assert calculate_machine_utilisation(0, 0) is None


def test_running_every_minute_is_full_utilisation():
    assert calculate_machine_utilisation(CALENDAR, CALENDAR) == pytest.approx(1.0)


# ---------------------------- Invalid input -------------------------------

def test_downtime_longer_than_planned_is_rejected():
    with pytest.raises(ValueError, match="downtime_min"):
        calculate_downtime_pct(5_000, PLANNED)


def test_unplanned_more_than_total_downtime_is_rejected():
    with pytest.raises(ValueError, match="unplanned_downtime_min"):
        calculate_unplanned_downtime_share(400, DOWNTIME)


def test_run_time_longer_than_calendar_is_rejected():
    with pytest.raises(ValueError, match="run_time_min"):
        calculate_machine_utilisation(11_000, CALENDAR)


@pytest.mark.parametrize(
    ("func", "args"),
    [
        (calculate_downtime_pct, (-1, PLANNED)),
        (calculate_unplanned_downtime_share, (UNPLANNED, -1)),
        (calculate_machine_utilisation, (-1, CALENDAR)),
    ],
)
def test_negative_values_are_rejected(func, args):
    with pytest.raises(ValueError):
        func(*args)


# ===========================================================================
# YOUR TESTS
# Add at least 4 tests of your own below. Ideas:
#   * A machine planned 24/7 (planned time == calendar time): how do
#     availability and utilisation compare then?
#   * All downtime unplanned: what share do you expect?
#   * A second worked example from your ChatGPT lessons, calculated BY HAND
#   * Error message for calculate_machine_utilisation names "calendar_time_min"
#     when calendar time is negative
# ===========================================================================

def test_planned_24_7_makes_utilisation_equal_availability():
    # Planned time == calendar time (10,080 min), 360 min down -> run 9,720.
    # With the same denominator, the two KPIs give the same answer: 0.964285...
    availability = calculate_availability(CALENDAR, DOWNTIME)
    utilisation = calculate_machine_utilisation(CALENDAR - DOWNTIME, CALENDAR)
    assert utilisation == pytest.approx(availability)
    assert utilisation == pytest.approx(9720 / 10080)


def test_all_downtime_unplanned_gives_share_of_one():
    assert calculate_unplanned_downtime_share(DOWNTIME, DOWNTIME) == pytest.approx(1.0)


def test_second_worked_example():
    # One day, three 8-hour shifts planned: 1,440 min planned = 1,440 calendar.
    # Down 120 min, of which 30 unplanned. Run time 1,320 min.
    #   Downtime %      = 120 / 1,440 = 0.083333...
    #   Unplanned share =  30 / 120   = 0.25
    #   Utilisation     = 1,320 / 1,440 = 0.916666...
    assert calculate_downtime_pct(120, 1440) == pytest.approx(1 / 12)
    assert calculate_unplanned_downtime_share(30, 120) == pytest.approx(0.25)
    assert calculate_machine_utilisation(1320, 1440) == pytest.approx(11 / 12)


def test_utilisation_error_message_names_calendar_time():
    with pytest.raises(ValueError, match="calendar_time_min"):
        calculate_machine_utilisation(RUN_TIME, -1)

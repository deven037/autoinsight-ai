"""Unit tests for the plant simulator (Topic 1.5). Small hand-made inputs, no files."""

import numpy as np
import pandas as pd
import pytest

from autoinsight.simulation import plant
from autoinsight.simulation.production import (
    downtime_events,
    merge_intervals,
    minutes_per_shift,
    shift_grid,
    simulate_production,
)
from autoinsight.simulation.supply import simulate_supply

T = pd.Timestamp


def intervals(*pairs):
    return pd.DataFrame([(T(a), T(b)) for a, b in pairs], columns=["start", "end"])


# ----------------------------- shifts and intervals -----------------------

def test_shift_grid_covers_the_year():
    grid = shift_grid()
    assert len(grid) == 365 * 3
    assert grid["shift_start"].iloc[0] == T("2015-01-01 06:00")
    assert grid["shift_start"].iloc[-1] == T("2015-12-31 22:00")
    # The night shift starting 31 Dec 22:00 belongs to 31 Dec.
    assert grid["production_date"].iloc[-1] == T("2015-12-31")


def test_merge_intervals_overlap_touch_and_gap():
    merged = merge_intervals(intervals(
        ("2015-01-01 06:00", "2015-01-01 08:00"),
        ("2015-01-01 07:00", "2015-01-01 09:00"),   # overlaps the first
        ("2015-01-01 09:00", "2015-01-01 10:00"),   # touches: still one stop
        ("2015-01-01 12:00", "2015-01-01 13:00"),   # separate
    ))
    assert merged.values.tolist() == [[T("2015-01-01 06:00"), T("2015-01-01 10:00")],
                                      [T("2015-01-01 12:00"), T("2015-01-01 13:00")]]


def test_minutes_split_over_shift_boundary():
    starts = pd.DatetimeIndex(["2015-01-01 06:00", "2015-01-01 14:00", "2015-01-01 22:00"])
    # 13:00-15:30: 60 min in the early shift, 90 in the late one.
    minutes = minutes_per_shift(intervals(("2015-01-01 13:00", "2015-01-01 15:30")), starts)
    assert minutes.tolist() == [60.0, 90.0, 0.0]


def test_minutes_outside_the_shifts_are_ignored():
    starts = pd.DatetimeIndex(["2015-01-01 06:00", "2015-01-01 14:00"])
    minutes = minutes_per_shift(intervals(("2015-01-01 05:00", "2015-01-01 07:00"),
                                          ("2015-01-01 21:00", "2015-01-02 02:00")), starts)
    assert minutes.tolist() == [60.0, 60.0]


# ----------------------------- downtime events ----------------------------

def events_frames():
    failures = pd.DataFrame({
        "datetime": pd.to_datetime(["2015-03-01 06:00", "2014-12-01 06:00", "2015-03-01 06:00"]),
        "machine_id": [12, 12, 101],            # 2014 and machine 101 are outside the simulation
        "failure": ["comp1", "comp2", "comp1"],
    })
    maint = pd.DataFrame({
        "datetime": pd.to_datetime(["2015-03-01 06:00", "2015-04-01 06:00"]),
        "machine_id": [12, 95],
        "comp": ["comp1", "comp3"],             # the first is the repair of the failure
    })
    return failures, maint


def test_downtime_events_link_machines_to_lines_and_skip_repairs():
    events = downtime_events(np.random.default_rng(0), *events_frames())
    assert events[["line_code", "kind"]].values.tolist() == [["L02", "unplanned"],
                                                             ["L10", "planned"]]
    planned = events[events["kind"] == "planned"].iloc[0]
    assert planned["end"] - planned["start"] == pd.Timedelta(minutes=60)
    unplanned = events[events["kind"] == "unplanned"].iloc[0]
    assert unplanned["end"] - unplanned["start"] >= pd.Timedelta(minutes=30)


# ----------------------------- production ---------------------------------

@pytest.fixture(scope="module")
def production():
    return simulate_production(np.random.default_rng(1), *events_frames())


def test_production_has_one_row_per_line_per_shift(production):
    assert len(production) == len(plant.LINES) * 365 * 3
    assert not production.duplicated(["line_code", "production_date", "shift_code"]).any()


def test_production_rows_obey_the_database_rules(production):
    p = production
    downtime = p["planned_downtime_minutes"] + p["unplanned_downtime_minutes"]
    assert (downtime <= p["planned_minutes"]).all()
    assert (p["good_count"] + p["rework_count"] + p["scrap_count"] == p["total_count"]).all()
    run = p["planned_minutes"] - downtime
    assert (p["total_count"] * p["ideal_cycle_time_min"] <= run + 1e-6).all()
    assert (p[["total_count", "good_count", "rework_count", "scrap_count"]] >= 0).all().all()


def test_failure_shows_up_as_downtime_on_its_line(production):
    shift = production[(production["line_code"] == "L02")
                       & (production["production_date"] == T("2015-03-01"))
                       & (production["shift_code"] == "early")].iloc[0]
    assert shift["unplanned_downtime_minutes"] >= 30   # the comp1 repair on machine 12


def test_night_shift_makes_more_defects(production):
    night = production["shift_code"] == "night"
    defect = 1 - production["good_count"].sum() / production["total_count"].sum()
    night_defect = 1 - (production.loc[night, "good_count"].sum()
                        / production.loc[night, "total_count"].sum())
    assert night_defect > defect


# ----------------------------- supply -------------------------------------

@pytest.fixture(scope="module")
def supply(production):
    return simulate_supply(np.random.default_rng(2), production)


def test_deliveries_obey_the_database_rules(supply):
    deliveries, _ = supply
    assert deliveries["po_number"].is_unique
    assert (deliveries["promised_date"] >= deliveries["order_date"]).all()
    assert (deliveries["delivered_date"] >= deliveries["promised_date"]).all()
    assert (deliveries["quantity_rejected"] <= deliveries["quantity_delivered"]).all()
    assert (deliveries["quantity_ordered"] % plant.ORDER_LOT == 0).all()


def test_inventory_balances_every_day(supply):
    _, inventory = supply
    assert len(inventory) == len(plant.MATERIALS) * 365
    assert (inventory["closing_qty"] >= 0).all()
    for _, rows in inventory.groupby("material_code"):
        previous = rows["closing_qty"].shift(1)
        expected = (previous + rows["received_qty"] - rows["consumed_qty"]).clip(lower=0)
        # Each value is rounded to 2 decimals, so allow a cent of difference per term.
        assert np.allclose(rows["closing_qty"].iloc[1:], expected.iloc[1:], atol=0.03)


def test_receipts_match_accepted_deliveries(supply):
    deliveries, inventory = supply
    in_year = deliveries["delivered_date"] <= T("2015-12-31")
    accepted = (deliveries.loc[in_year, "quantity_delivered"]
                - deliveries.loc[in_year, "quantity_rejected"]).sum()
    assert inventory["received_qty"].sum() == pytest.approx(accepted)

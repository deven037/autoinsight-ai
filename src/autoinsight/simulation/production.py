"""Simulated production per line per shift, driven by the real Azure PdM events.

How a shift's numbers are made (docs/design/simulator_design.md, section 3):
  1. Downtime: each Azure failure on one of the line's machines stops the whole line
     for a repair time; each scheduled maintenance stops it for 60 minutes. Overlapping
     stops on the same line count once. Minutes are split over the shifts they touch.
     Short "minor stops" are added on top (Poisson).
  2. Run time = planned minutes - downtime.
  3. Parts made = run time x performance / ideal cycle time (performance < 1, with noise).
  4. Good parts (right first time) = Binomial; the defective rest is reworked or scrapped.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from autoinsight.simulation import plant
from autoinsight.simulation.building_blocks import (
    add_relative_noise,
    good_parts,
    poisson_counts,
)

SHIFT_LENGTH = pd.Timedelta(minutes=plant.SHIFT_CALENDAR_MIN)


def shift_grid() -> pd.DataFrame:
    """One row per shift of the simulated year: start time, date it belongs to, shift code."""
    days = pd.date_range(plant.FIRST_DAY, plant.LAST_DAY, freq="D")
    starts = pd.DatetimeIndex([day + plant.DAY_START + i * SHIFT_LENGTH
                               for day in days for i in range(len(plant.SHIFT_CODES))])
    return pd.DataFrame({
        "shift_start": starts,
        # Shifts start at 06:00, 14:00 and 22:00, so the start date is the production
        # date: a night shift belongs to the date it starts on (core.dim_shift).
        "production_date": starts.normalize(),
        "shift_code": list(plant.SHIFT_CODES) * len(days),
    })


# --------------------------------------------------------------------------- downtime

def downtime_events(rng: np.random.Generator, failures: pd.DataFrame,
                    maintenance: pd.DataFrame) -> pd.DataFrame:
    """Turn Azure failures and maintenance into stop intervals per line.

    ``failures`` has columns datetime, machine_id, failure (component).
    ``maintenance`` has columns datetime, machine_id, comp.
    A maintenance row at the same machine, time and component as a failure is the
    repair OF that failure, so it isn't counted again as planned maintenance.

    Returns columns: line_code, start, end, kind ("unplanned" or "planned").
    """
    in_year = _in_simulated_year
    failures = failures[in_year(failures)].sort_values(["machine_id", "datetime", "failure"])
    maintenance = maintenance[in_year(maintenance)]

    repairs = add_relative_noise(rng, failures["failure"].map(plant.REPAIR_MINUTES).to_numpy(),
                                 plant.REPAIR_NOISE)
    repairs = np.maximum(repairs, plant.MIN_REPAIR_MINUTES)
    unplanned = pd.DataFrame({
        "machine_id": failures["machine_id"].to_numpy(),
        "start": failures["datetime"].to_numpy(),
        "minutes": repairs,
        "kind": "unplanned",
    })

    matched = maintenance.merge(
        failures.rename(columns={"failure": "comp"})[["datetime", "machine_id", "comp"]],
        on=["datetime", "machine_id", "comp"], how="left", indicator=True)
    scheduled = matched[matched["_merge"] == "left_only"]
    planned = pd.DataFrame({
        "machine_id": scheduled["machine_id"].to_numpy(),
        "start": scheduled["datetime"].to_numpy(),
        "minutes": plant.PLANNED_MAINTENANCE_MINUTES,
        "kind": "planned",
    })

    events = pd.concat([unplanned, planned], ignore_index=True)
    events["line_code"] = events["machine_id"].map(plant.line_for_machine)
    events["end"] = events["start"] + pd.to_timedelta(events["minutes"], unit="min")
    return events[["line_code", "start", "end", "kind"]]


def _in_simulated_year(events: pd.DataFrame) -> pd.Series:
    year_start = plant.FIRST_DAY + plant.DAY_START
    year_end = plant.LAST_DAY + pd.Timedelta(days=1) + plant.DAY_START
    machine_ok = events["machine_id"].between(1, len(plant.LINES) * plant.MACHINES_PER_LINE)
    return machine_ok & (events["datetime"] >= year_start) & (events["datetime"] < year_end)


def merge_intervals(intervals: pd.DataFrame) -> pd.DataFrame:
    """Merge overlapping or touching [start, end) intervals into one.

    Two machines of a line down at the same time stop the line once, not twice.
    """
    if intervals.empty:
        return intervals[["start", "end"]].copy()
    ordered = intervals.sort_values("start")
    merged: list[list[pd.Timestamp]] = []
    for start, end in zip(ordered["start"], ordered["end"], strict=True):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return pd.DataFrame(merged, columns=["start", "end"])


def minutes_per_shift(intervals: pd.DataFrame, shift_starts: pd.DatetimeIndex) -> np.ndarray:
    """Split intervals over consecutive, equally long shifts; minutes of overlap per shift.

    Intervals (or parts of them) outside the shifts are ignored.
    """
    minutes = np.zeros(len(shift_starts))
    if intervals.empty or len(shift_starts) == 0:
        return minutes
    origin = shift_starts[0]
    for start, end in zip(intervals["start"], intervals["end"], strict=True):
        first = max(0, int((start - origin) // SHIFT_LENGTH))
        last = min(len(shift_starts) - 1, int((end - origin) // SHIFT_LENGTH))
        for i in range(first, last + 1):
            shift_start = shift_starts[i]
            overlap = min(end, shift_start + SHIFT_LENGTH) - max(start, shift_start)
            minutes[i] += max(overlap.total_seconds() / 60, 0.0)
    return minutes


# --------------------------------------------------------------------------- production

def simulate_production(rng: np.random.Generator, failures: pd.DataFrame,
                        maintenance: pd.DataFrame) -> pd.DataFrame:
    """One row per line per shift of 2015 (10 lines x 1,095 shifts = 10,950 rows)."""
    grid = shift_grid()
    events = downtime_events(rng, failures, maintenance)

    frames = []
    for line in plant.LINES:
        line_events = events[events["line_code"] == line.code]
        frame = grid.copy()
        frame["line_code"] = line.code
        frame["ideal_cycle_time_min"] = line.ideal_cycle_time_min
        for kind in ("planned", "unplanned"):
            merged = merge_intervals(line_events[line_events["kind"] == kind])
            frame[f"{kind}_event_minutes"] = minutes_per_shift(merged, grid["shift_start"])
        frames.append(frame)
    shifts = pd.concat(frames, ignore_index=True)
    n = len(shifts)

    # 1. Downtime. Minor stops add to unplanned time. Unplanned stops take priority:
    #    planned work can only use what is left of the planned minutes.
    minor = poisson_counts(rng, plant.MINOR_STOPS_PER_SHIFT, n) * plant.MINOR_STOP_MINUTES
    unplanned = np.minimum(shifts["unplanned_event_minutes"] + minor, plant.PLANNED_MIN)
    planned = np.minimum(shifts["planned_event_minutes"], plant.PLANNED_MIN - unplanned)
    shifts["planned_minutes"] = plant.PLANNED_MIN
    shifts["unplanned_downtime_minutes"] = np.round(unplanned, 1)
    shifts["planned_downtime_minutes"] = np.round(planned, 1)
    # Rounding can push the sum 0.1 over planned; take it off planned downtime.
    over = (shifts["unplanned_downtime_minutes"] + shifts["planned_downtime_minutes"]
            - plant.PLANNED_MIN).clip(lower=0)
    shifts["planned_downtime_minutes"] = (shifts["planned_downtime_minutes"] - over).round(1)

    # 2-3. Run time and parts made.
    run_minutes = (plant.PLANNED_MIN - shifts["planned_downtime_minutes"]
                   - shifts["unplanned_downtime_minutes"])
    base = shifts["line_code"].map({line.code: line.base_performance for line in plant.LINES})
    is_night = shifts["shift_code"] == "night"
    is_monday_early = (shifts["shift_code"] == "early") & (
        shifts["production_date"].dt.day_of_week == 0)
    target = (base - is_night * plant.NIGHT_PERFORMANCE_DROP
              - is_monday_early * plant.MONDAY_EARLY_PERFORMANCE_DROP)
    performance = np.clip(add_relative_noise(rng, target.to_numpy(), plant.PERFORMANCE_NOISE),
                          0.0, 1.0)
    total = np.floor(run_minutes * performance / shifts["ideal_cycle_time_min"] + 1e-9)
    shifts["total_count"] = total.astype("int64")

    # 4. Quality. Each (line, night or not) group has its own defect rate.
    good = np.zeros(n, dtype="int64")
    for line in plant.LINES:
        for night in (False, True):
            rows = ((shifts["line_code"] == line.code) & (is_night == night)).to_numpy()
            rate = line.base_defect_rate * (plant.NIGHT_DEFECT_FACTOR if night else 1.0)
            good[rows] = good_parts(rng, shifts.loc[rows, "total_count"].to_numpy(), rate)
    defective = shifts["total_count"].to_numpy() - good
    rework = rng.binomial(defective, plant.REWORK_SHARE)
    shifts["good_count"] = good
    shifts["rework_count"] = rework
    shifts["scrap_count"] = defective - rework

    columns = ["line_code", "production_date", "shift_code", "planned_minutes",
               "planned_downtime_minutes", "unplanned_downtime_minutes",
               "ideal_cycle_time_min", "total_count", "good_count", "rework_count",
               "scrap_count"]
    return shifts[columns]

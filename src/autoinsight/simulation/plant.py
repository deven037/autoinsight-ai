"""The simulated plant: every assumption the simulator uses, in one place.

All of this is INVENTED for the project (data_source = 'project_simulated').
Names are fictional. docs/design/simulator_design.md explains each choice.
Changing a value here changes the generated data; record why in the design doc.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

SEED = 2015

# The simulated year matches the Azure PdM telemetry: 2015-01-01 06:00 to 2016-01-01 06:00.
FIRST_DAY = pd.Timestamp("2015-01-01")
LAST_DAY = pd.Timestamp("2015-12-31")
DAY_START = pd.Timedelta(hours=6)            # the early shift starts at 06:00

# ---------------------------------------------------------------- shifts

SHIFT_CODES = ("early", "late", "night")     # 06-14, 14-22, 22-06 (same as core.dim_shift)
SHIFT_CALENDAR_MIN = 480
PLANNED_MIN = 450                            # 480 minus a 30-minute break

# Night shift runs a little slower and makes more defects; the first shift of the
# week (Monday early) is slower while the line warms up after the weekend changeover.
NIGHT_PERFORMANCE_DROP = 0.03
NIGHT_DEFECT_FACTOR = 1.3
MONDAY_EARLY_PERFORMANCE_DROP = 0.02


# ---------------------------------------------------------------- lines

@dataclass(frozen=True)
class Line:
    code: str
    product: str
    ideal_cycle_time_min: float   # fastest possible time per part
    base_performance: float       # usual share of ideal speed actually reached
    base_defect_rate: float       # share of parts not right first time


LINES = (
    Line("L01", "Brake caliper", 0.80, 0.93, 0.012),
    Line("L02", "Brake disc", 0.60, 0.95, 0.008),
    Line("L03", "Steering knuckle", 1.10, 0.90, 0.020),
    Line("L04", "Control arm", 0.90, 0.92, 0.015),
    Line("L05", "Wheel hub", 0.70, 0.94, 0.010),
    Line("L06", "Door hinge", 0.40, 0.96, 0.006),
    Line("L07", "Seat frame", 1.50, 0.89, 0.025),
    Line("L08", "Exhaust manifold", 1.20, 0.88, 0.030),
    Line("L09", "Gearbox housing", 2.00, 0.91, 0.018),
    Line("L10", "Engine bracket", 0.50, 0.95, 0.009),
)
MACHINES_PER_LINE = 10   # line 1 = machines 1-10, line 2 = 11-20, ...


def line_for_machine(machine_id: int) -> str:
    """Line code of an Azure machine (1-100)."""
    if not 1 <= machine_id <= len(LINES) * MACHINES_PER_LINE:
        raise ValueError(f"machine {machine_id} is outside 1-{len(LINES) * MACHINES_PER_LINE}")
    return LINES[(machine_id - 1) // MACHINES_PER_LINE].code


PERFORMANCE_NOISE = 0.03          # relative sd of performance from shift to shift
REWORK_SHARE = 0.6                # share of defective parts that can be reworked

# ---------------------------------------------------------------- downtime

# Azure PdM has no repair durations, so we assume an average per component
# (minutes) and vary it by +/- 30% (relative sd). Minimum 30 minutes.
REPAIR_MINUTES = {"comp1": 240.0, "comp2": 180.0, "comp3": 300.0, "comp4": 120.0}
REPAIR_NOISE = 0.30
MIN_REPAIR_MINUTES = 30.0
# Scheduled maintenance (an Azure maintenance row with no failure behind it).
PLANNED_MAINTENANCE_MINUTES = 60.0
# Short stops (jams, sensor trips) too small to log as failures.
MINOR_STOPS_PER_SHIFT = 1.5
MINOR_STOP_MINUTES = 5.0


# ---------------------------------------------------------------- supply chain

@dataclass(frozen=True)
class Supplier:
    code: str
    name: str
    lead_time_days: int
    on_time_rate: float
    mean_days_late: float
    in_full_rate: float
    defect_ppm: float           # rejected parts per million delivered


SUPPLIERS = (
    Supplier("S01", "Steel supplier (fictional)", 7, 0.95, 2.0, 0.97, 300),
    Supplier("S02", "Foundry (fictional)", 10, 0.88, 3.0, 0.93, 900),
    Supplier("S03", "Aluminium supplier (fictional)", 14, 0.92, 2.5, 0.95, 500),
    Supplier("S04", "Tube supplier (fictional)", 12, 0.80, 4.0, 0.90, 1_500),
    Supplier("S05", "Bearings and fasteners supplier (fictional)", 5, 0.97, 1.5, 0.98, 150),
)


@dataclass(frozen=True)
class Material:
    code: str
    name: str
    unit: str
    unit_cost_eur: float
    supplier: str
    usage_per_part: dict[str, float]   # line code -> quantity used per part made


MATERIALS = (
    Material("M01", "Steel sheet", "kg", 0.90, "S01",
             {"L04": 2.5, "L06": 0.3, "L07": 4.0, "L10": 0.4}),
    Material("M02", "Cast iron", "kg", 0.70, "S02", {"L02": 6.5, "L03": 5.0, "L05": 4.0}),
    Material("M03", "Aluminium ingot", "kg", 2.40, "S03", {"L01": 2.0, "L09": 9.0}),
    Material("M04", "Stainless tube", "m", 3.10, "S04", {"L08": 1.5}),
    Material("M05", "Bearing", "pcs", 1.80, "S05", {"L03": 1, "L05": 2}),
    Material("M06", "Fastener", "pcs", 0.05, "S05", {line.code: 8 for line in LINES}),
)

ORDER_WEEKDAY = 0            # purchase orders go out every Monday
SAFETY_STOCK_DAYS = 7        # order up to: lead time + 1 week of cover + safety stock
OPENING_STOCK_DAYS = 21
ORDER_LOT = 100              # order quantities are rounded up to whole lots
SHORT_DELIVERY_RANGE = (0.85, 0.99)   # a short delivery brings 85-99% of the order


# ---------------------------------------------------------------- dirty data (requirement R3)

# Exact counts, so the data quality report can be checked against them.
PRODUCTION_MISSING_GOOD_COUNT = 22
PRODUCTION_OUTLIERS = 5          # total_count typed with an extra zero (x10)
PRODUCTION_DUPLICATES = 8
DELIVERY_MISSING_QUANTITY = 3
DELIVERY_DUPLICATES = 2

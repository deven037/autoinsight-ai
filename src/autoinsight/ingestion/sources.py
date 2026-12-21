"""What each source file looks like, and which rules its rows must pass.

The rules here are the table-specific ones. Rules that every table gets
(not null, valid type, unique key, known references, inside the calendar) are added
automatically in ``autoinsight.ingestion.validate``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Literal

import pandas as pd

from autoinsight.validation.checks import (
    allowed_value_violations,
    duplicate_violations,
    range_violations,
)

ColumnType = Literal["text", "int", "float", "date", "timestamp", "flag"]
Severity = Literal["error", "warning"]

# Label stored in every core/ml row (see ADR-001).
DATA_SOURCE = "public_synthetic"      # Azure PdM and AI4I
SIMULATED = "project_simulated"       # our own simulator (Topic 1.5)

# Azure PdM has 1,000 machines; the project uses machines 1-100 (data/README.md).
MAX_MACHINE_ID = 100


@dataclass(frozen=True)
class Rule:
    """One data quality rule.

    ``check`` receives the typed DataFrame and returns True where a row breaks
    the rule. Severity "error" sends the row to quarantine; "warning" only
    reports it, and the row still loads.
    """

    name: str
    check: Callable[[pd.DataFrame], pd.Series]
    severity: Severity = "error"


@dataclass(frozen=True)
class TableSpec:
    """How to read one source file and which rules apply to it."""

    name: str                      # also the raw table name: raw.<name>
    source: str                    # pipeline source: "azure_pdm", "ai4i" or "simulator"
    file: str                      # path under data/
    columns: dict[str, str]        # header in the file -> raw column name (file order)
    types: dict[str, ColumnType]   # raw column -> type it must parse as
    key: tuple[str, ...]           # columns that identify a row (checked for duplicates)
    rules: tuple[Rule, ...] = ()
    scope_column: str | None = None  # machine ID column: keep machines 1-100 only
    # column -> name of a set of valid values, e.g. {"machine_id": "machine"} gives
    # the rule "known_machine". The sets are supplied at run time (validate.Context).
    references: dict[str, str] = field(default_factory=dict)
    calendar_columns: tuple[str, ...] = ()  # dates that must fall inside core.dim_date


def allowed(column: str, values: Iterable[object]) -> Rule:
    values = tuple(values)
    return Rule(f"allowed:{column}", lambda df: allowed_value_violations(df, column, values))


def in_range(column: str, minimum: float | None = None, maximum: float | None = None) -> Rule:
    return Rule(f"range:{column}", lambda df: range_violations(df, column, minimum, maximum))


def matches(column: str, pattern: str) -> Rule:
    """Validity: text must match a regular expression (e.g. line codes "L01")."""
    def check(df: pd.DataFrame) -> pd.Series:
        values = df[column]
        return values.notna() & ~values.astype("string").str.fullmatch(pattern).fillna(False)
    return Rule(f"format:{column}", check)


def _failure_without_matching_mode(df: pd.DataFrame) -> pd.Series:
    """AI4I consistency: machine_failure should be 1 exactly when a mode flag is 1.

    The published data breaks this in 27 rows (data/README.md). It is a warning,
    not an error: ml.ai4i_observation must hold the data as published.
    """
    any_mode = df[["twf", "hdf", "pwf", "osf", "rnf"]].fillna(False).any(axis=1)
    differs = df["machine_failure"] != any_mode
    return (differs & df["machine_failure"].notna()).fillna(False).astype(bool)


def _unique_when_present(df: pd.DataFrame, column: str) -> pd.Series:
    """Uniqueness for a column that isn't the key (missing values are the null rule's job)."""
    return duplicate_violations(df, [column]) & df[column].notna()


COMPONENTS = ("comp1", "comp2", "comp3", "comp4")

AZURE_MACHINES = TableSpec(
    name="azure_machines",
    source="azure_pdm",
    file="external/azure_pdm/machines.csv",
    columns={"machineID": "machine_id", "model": "model", "age": "age"},
    types={"machine_id": "int", "model": "text", "age": "int"},
    key=("machine_id",),
    rules=(
        allowed("model", ("model1", "model2", "model3", "model4")),
        in_range("age", 0, 60),  # same limits as core.dim_machine
    ),
    scope_column="machine_id",
)

AZURE_TELEMETRY = TableSpec(
    name="azure_telemetry",
    source="azure_pdm",
    file="external/azure_pdm/telemetry.csv",
    columns={
        "datetime": "datetime", "machineID": "machine_id", "volt": "volt",
        "rotate": "rotate", "pressure": "pressure", "vibration": "vibration",
    },
    types={
        "datetime": "timestamp", "machine_id": "int", "volt": "float",
        "rotate": "float", "pressure": "float", "vibration": "float",
    },
    key=("machine_id", "datetime"),
    # Physical quantities can't be negative. No upper limits: we don't know the
    # machines' real operating limits (design Q4), so we don't invent them.
    rules=tuple(in_range(c, minimum=0) for c in ("volt", "rotate", "pressure", "vibration")),
    scope_column="machine_id",
    references={"machine_id": "machine"},
    calendar_columns=("datetime",),
)

AZURE_ERRORS = TableSpec(
    name="azure_errors",
    source="azure_pdm",
    file="external/azure_pdm/errors.csv",
    columns={"datetime": "datetime", "machineID": "machine_id", "errorID": "error_id"},
    types={"datetime": "timestamp", "machine_id": "int", "error_id": "text"},
    key=("machine_id", "datetime", "error_id"),
    rules=(allowed("error_id", ("error1", "error2", "error3", "error4", "error5")),),
    scope_column="machine_id",
    references={"machine_id": "machine"},
    calendar_columns=("datetime",),
)

AZURE_MAINT = TableSpec(
    name="azure_maint",
    source="azure_pdm",
    file="external/azure_pdm/maint.csv",
    columns={"datetime": "datetime", "machineID": "machine_id", "comp": "comp"},
    types={"datetime": "timestamp", "machine_id": "int", "comp": "text"},
    key=("machine_id", "datetime", "comp"),
    rules=(allowed("comp", COMPONENTS),),
    scope_column="machine_id",
    references={"machine_id": "machine"},
    calendar_columns=("datetime",),
)

AZURE_FAILURES = TableSpec(
    name="azure_failures",
    source="azure_pdm",
    file="external/azure_pdm/failures.csv",
    columns={"datetime": "datetime", "machineID": "machine_id", "failure": "failure"},
    types={"datetime": "timestamp", "machine_id": "int", "failure": "text"},
    key=("machine_id", "datetime", "failure"),
    rules=(allowed("failure", COMPONENTS),),
    scope_column="machine_id",
    references={"machine_id": "machine"},
    calendar_columns=("datetime",),
)

AI4I = TableSpec(
    name="ai4i",
    source="ai4i",
    file="external/ai4i2020/ai4i2020.csv",
    columns={
        "UDI": "udi", "Product ID": "product_id", "Type": "type",
        "Air temperature [K]": "air_temperature_k",
        "Process temperature [K]": "process_temperature_k",
        "Rotational speed [rpm]": "rotational_speed_rpm",
        "Torque [Nm]": "torque_nm", "Tool wear [min]": "tool_wear_min",
        "Machine failure": "machine_failure",
        "TWF": "twf", "HDF": "hdf", "PWF": "pwf", "OSF": "osf", "RNF": "rnf",
    },
    types={
        "udi": "int", "product_id": "text", "type": "text",
        "air_temperature_k": "float", "process_temperature_k": "float",
        "rotational_speed_rpm": "int", "torque_nm": "float", "tool_wear_min": "int",
        "machine_failure": "flag",
        "twf": "flag", "hdf": "flag", "pwf": "flag", "osf": "flag", "rnf": "flag",
    },
    key=("udi",),
    rules=(
        Rule("unique:product_id",
             lambda df: _unique_when_present(df, "product_id")),
        allowed("type", ("L", "M", "H")),
        # 250-400 K is about -23 to 127 degC: generous limits for a factory floor.
        in_range("air_temperature_k", 250, 400),
        in_range("process_temperature_k", 250, 400),
        in_range("rotational_speed_rpm", minimum=0),
        in_range("torque_nm", minimum=0),
        in_range("tool_wear_min", 0, 32_767),  # SMALLINT in ml.ai4i_observation
        Rule("failure_matches_modes", _failure_without_matching_mode, severity="warning"),
    ),
)




# ---------------------------------------------------------------- simulator (Topic 1.5)
# Consistency rules compare columns of one row. Rows with a missing value in those
# columns are skipped: not_null already reports them (one problem, one rule).

def _row_rule(name: str, columns: list[str],
              broken: Callable[[pd.DataFrame], pd.Series]) -> Rule:
    def check(df: pd.DataFrame) -> pd.Series:
        complete = df[columns].notna().all(axis=1)
        return (broken(df).fillna(False).astype(bool)) & complete
    return Rule(name, check)


DOWNTIME_WITHIN_PLANNED = _row_rule(
    "downtime_within_planned",
    ["planned_downtime_minutes", "unplanned_downtime_minutes", "planned_minutes"],
    lambda df: df["planned_downtime_minutes"] + df["unplanned_downtime_minutes"]
    > df["planned_minutes"])
PARTS_ADD_UP = _row_rule(
    "parts_add_up", ["good_count", "rework_count", "scrap_count", "total_count"],
    lambda df: df["good_count"] + df["rework_count"] + df["scrap_count"] != df["total_count"])
# Parts x ideal cycle time can't exceed the time the line actually ran.
# Catches typing errors such as an extra zero. 1e-6 allows for float rounding.
OUTPUT_POSSIBLE = _row_rule(
    "output_possible",
    ["total_count", "ideal_cycle_time_min", "planned_minutes",
     "planned_downtime_minutes", "unplanned_downtime_minutes"],
    lambda df: df["total_count"] * df["ideal_cycle_time_min"]
    > df["planned_minutes"] - df["planned_downtime_minutes"]
    - df["unplanned_downtime_minutes"] + 1e-6)
REJECTED_WITHIN_DELIVERED = _row_rule(
    "rejected_within_delivered", ["quantity_rejected", "quantity_delivered"],
    lambda df: df["quantity_rejected"] > df["quantity_delivered"])
DATES_IN_ORDER = _row_rule(
    "dates_in_order", ["order_date", "promised_date", "delivered_date"],
    lambda df: (df["promised_date"] < df["order_date"])
    | (df["delivered_date"] < df["order_date"]))

SIM_LINES = TableSpec(
    name="sim_lines", source="simulator", file="simulated/lines.csv",
    columns={c: c for c in ("line_code", "product_name", "ideal_cycle_time_min")},
    types={"line_code": "text", "product_name": "text", "ideal_cycle_time_min": "float"},
    key=("line_code",),
    rules=(matches("line_code", r"L[0-9]{2}"), in_range("ideal_cycle_time_min", 0.001, 60)),
)
SIM_MACHINE_LINES = TableSpec(
    name="sim_machine_lines", source="simulator", file="simulated/machine_lines.csv",
    columns={"machine_id": "machine_id", "line_code": "line_code"},
    types={"machine_id": "int", "line_code": "text"},
    key=("machine_id",),
    references={"machine_id": "machine", "line_code": "line"},
)
SIM_SUPPLIERS = TableSpec(
    name="sim_suppliers", source="simulator", file="simulated/suppliers.csv",
    columns={"supplier_code": "supplier_code", "supplier_name": "supplier_name"},
    types={"supplier_code": "text", "supplier_name": "text"},
    key=("supplier_code",),
    rules=(matches("supplier_code", r"S[0-9]{2}"),),
)
SIM_MATERIALS = TableSpec(
    name="sim_materials", source="simulator", file="simulated/materials.csv",
    columns={c: c for c in ("material_code", "material_name", "unit", "unit_cost_eur",
                            "supplier_code")},
    types={"material_code": "text", "material_name": "text", "unit": "text",
           "unit_cost_eur": "float", "supplier_code": "text"},
    key=("material_code",),
    rules=(matches("material_code", r"M[0-9]{2}"), in_range("unit_cost_eur", minimum=0)),
    references={"supplier_code": "supplier"},
)
SIM_PRODUCTION = TableSpec(
    name="sim_production", source="simulator", file="simulated/production.csv",
    columns={c: c for c in (
        "line_code", "production_date", "shift_code", "planned_minutes",
        "planned_downtime_minutes", "unplanned_downtime_minutes", "ideal_cycle_time_min",
        "total_count", "good_count", "rework_count", "scrap_count")},
    types={"line_code": "text", "production_date": "date", "shift_code": "text",
           "planned_minutes": "int", "planned_downtime_minutes": "float",
           "unplanned_downtime_minutes": "float", "ideal_cycle_time_min": "float",
           "total_count": "int", "good_count": "int", "rework_count": "int",
           "scrap_count": "int"},
    key=("line_code", "production_date", "shift_code"),
    rules=(
        in_range("planned_minutes", 0, 480),
        in_range("planned_downtime_minutes", minimum=0),
        in_range("unplanned_downtime_minutes", minimum=0),
        in_range("ideal_cycle_time_min", 0.001, 60),
        *(in_range(c, minimum=0)
          for c in ("total_count", "good_count", "rework_count", "scrap_count")),
        DOWNTIME_WITHIN_PLANNED, PARTS_ADD_UP, OUTPUT_POSSIBLE,
    ),
    references={"line_code": "line", "shift_code": "shift"},
    calendar_columns=("production_date",),
)
SIM_DELIVERIES = TableSpec(
    name="sim_deliveries", source="simulator", file="simulated/deliveries.csv",
    columns={c: c for c in (
        "po_number", "material_code", "supplier_code", "order_date", "promised_date",
        "delivered_date", "quantity_ordered", "quantity_delivered", "quantity_rejected")},
    types={"po_number": "text", "material_code": "text", "supplier_code": "text",
           "order_date": "date", "promised_date": "date", "delivered_date": "date",
           "quantity_ordered": "int", "quantity_delivered": "int",
           "quantity_rejected": "int"},
    key=("po_number",),
    rules=(
        matches("po_number", r"PO-[0-9]{5}"),
        in_range("quantity_ordered", minimum=1),
        in_range("quantity_delivered", minimum=0),
        in_range("quantity_rejected", minimum=0),
        REJECTED_WITHIN_DELIVERED, DATES_IN_ORDER,
    ),
    references={"material_code": "material", "supplier_code": "supplier"},
    calendar_columns=("order_date", "promised_date", "delivered_date"),
)
SIM_INVENTORY = TableSpec(
    name="sim_inventory", source="simulator", file="simulated/inventory.csv",
    columns={c: c for c in ("material_code", "inventory_date", "received_qty",
                            "consumed_qty", "closing_qty")},
    types={"material_code": "text", "inventory_date": "date", "received_qty": "float",
           "consumed_qty": "float", "closing_qty": "float"},
    key=("material_code", "inventory_date"),
    rules=tuple(in_range(c, minimum=0) for c in ("received_qty", "consumed_qty", "closing_qty")),
    references={"material_code": "material"},
    calendar_columns=("inventory_date",),
)

AZURE_SPECS = (AZURE_MACHINES, AZURE_TELEMETRY, AZURE_ERRORS, AZURE_MAINT, AZURE_FAILURES)
# Order matters inside a source: a table's references must be checked before it.
SIMULATOR_SPECS = (SIM_LINES, SIM_SUPPLIERS, SIM_MACHINE_LINES, SIM_MATERIALS,
                   SIM_PRODUCTION, SIM_DELIVERIES, SIM_INVENTORY)
SOURCES: dict[str, tuple[TableSpec, ...]] = {
    "azure_pdm": AZURE_SPECS, "ai4i": (AI4I,), "simulator": SIMULATOR_SPECS}

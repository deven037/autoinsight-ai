"""What each source file looks like, and which rules its rows must pass.

The rules here are the table-specific ones. Rules that every table gets
(not null, valid type, unique key, known machine, inside the calendar) are added
automatically in ``autoinsight.ingestion.validate``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Literal

import pandas as pd

from autoinsight.validation.checks import (
    allowed_value_violations,
    duplicate_violations,
    range_violations,
)

ColumnType = Literal["text", "int", "float", "timestamp", "flag"]
Severity = Literal["error", "warning"]

# Label stored in every core/ml row loaded from these files (see ADR-001).
DATA_SOURCE = "public_synthetic"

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
    source: str                    # pipeline source: "azure_pdm" or "ai4i"
    file: str                      # path under data/external/
    columns: dict[str, str]        # header in the file -> raw column name (file order)
    types: dict[str, ColumnType]   # raw column -> type it must parse as
    key: tuple[str, ...]           # columns that identify a row (checked for duplicates)
    rules: tuple[Rule, ...] = ()
    machine_column: str | None = None    # limits the file to machines 1-100
    must_reference_machine: bool = False  # machine must exist in valid machines
    timestamp_column: str | None = None   # must fall inside core.dim_date


def allowed(column: str, values: Iterable[object]) -> Rule:
    values = tuple(values)
    return Rule(f"allowed:{column}", lambda df: allowed_value_violations(df, column, values))


def in_range(column: str, minimum: float | None = None, maximum: float | None = None) -> Rule:
    return Rule(f"range:{column}", lambda df: range_violations(df, column, minimum, maximum))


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
    file="azure_pdm/machines.csv",
    columns={"machineID": "machine_id", "model": "model", "age": "age"},
    types={"machine_id": "int", "model": "text", "age": "int"},
    key=("machine_id",),
    rules=(
        allowed("model", ("model1", "model2", "model3", "model4")),
        in_range("age", 0, 60),  # same limits as core.dim_machine
    ),
    machine_column="machine_id",
)

AZURE_TELEMETRY = TableSpec(
    name="azure_telemetry",
    source="azure_pdm",
    file="azure_pdm/telemetry.csv",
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
    machine_column="machine_id",
    must_reference_machine=True,
    timestamp_column="datetime",
)

AZURE_ERRORS = TableSpec(
    name="azure_errors",
    source="azure_pdm",
    file="azure_pdm/errors.csv",
    columns={"datetime": "datetime", "machineID": "machine_id", "errorID": "error_id"},
    types={"datetime": "timestamp", "machine_id": "int", "error_id": "text"},
    key=("machine_id", "datetime", "error_id"),
    rules=(allowed("error_id", ("error1", "error2", "error3", "error4", "error5")),),
    machine_column="machine_id",
    must_reference_machine=True,
    timestamp_column="datetime",
)

AZURE_MAINT = TableSpec(
    name="azure_maint",
    source="azure_pdm",
    file="azure_pdm/maint.csv",
    columns={"datetime": "datetime", "machineID": "machine_id", "comp": "comp"},
    types={"datetime": "timestamp", "machine_id": "int", "comp": "text"},
    key=("machine_id", "datetime", "comp"),
    rules=(allowed("comp", COMPONENTS),),
    machine_column="machine_id",
    must_reference_machine=True,
    timestamp_column="datetime",
)

AZURE_FAILURES = TableSpec(
    name="azure_failures",
    source="azure_pdm",
    file="azure_pdm/failures.csv",
    columns={"datetime": "datetime", "machineID": "machine_id", "failure": "failure"},
    types={"datetime": "timestamp", "machine_id": "int", "failure": "text"},
    key=("machine_id", "datetime", "failure"),
    rules=(allowed("failure", COMPONENTS),),
    machine_column="machine_id",
    must_reference_machine=True,
    timestamp_column="datetime",
)

AI4I = TableSpec(
    name="ai4i",
    source="ai4i",
    file="ai4i2020/ai4i2020.csv",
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


AZURE_SPECS = (AZURE_MACHINES, AZURE_TELEMETRY, AZURE_ERRORS, AZURE_MAINT, AZURE_FAILURES)
SOURCES: dict[str, tuple[TableSpec, ...]] = {"azure_pdm": AZURE_SPECS, "ai4i": (AI4I,)}

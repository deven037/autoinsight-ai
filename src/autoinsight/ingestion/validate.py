"""Read a source file, parse its types and run its rules. No database access.

Flow for one table:
    read_source  -> raw DataFrame (all text, index = line number in the file)
    parse_types  -> typed DataFrame (same index; unparseable values become missing)
    validate     -> Validated: per-rule results, which rows pass, quarantine rows
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from autoinsight.ingestion.sources import MAX_MACHINE_ID, Rule, Severity, TableSpec
from autoinsight.validation.checks import (
    check_required_columns,
    duplicate_violations,
    missing_reference_violations,
    null_violations,
    range_violations,
)

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"
DATE_FORMAT = "%Y-%m-%d"


class SourceFormatError(ValueError):
    """The file can't be checked row by row (for example a column is missing)."""


# --------------------------------------------------------------------------- read

def read_source(path: Path, spec: TableSpec, chunksize: int | None = None) -> pd.DataFrame:
    """Read ``path`` as text, rename columns, and keep machines 1-100.

    Every value stays a string; only empty fields become missing. The index is
    ``source_row``: the data line number in the file (1 = first row after the
    header), so a quarantined row can be found in the original file.

    Raises:
        FileNotFoundError: The file doesn't exist.
        SourceFormatError: A required column is missing from the header.
    """
    options = {"encoding": "utf-8-sig"}  # utf-8-sig drops the byte-order mark AI4I starts with
    header = pd.read_csv(path, nrows=0, **options)
    missing = check_required_columns(header, list(spec.columns))
    if missing:
        raise SourceFormatError(f"{path.name}: missing column(s) {missing}")

    reader = pd.read_csv(
        path, dtype=str, keep_default_na=False, na_values=[""],
        usecols=list(spec.columns), chunksize=chunksize, **options,
    )
    chunks = [reader] if chunksize is None else reader
    parts = [_in_scope(chunk, spec) for chunk in chunks]
    raw = pd.concat(parts) if parts else header.astype(str)

    raw = raw.rename(columns=spec.columns)[list(spec.columns.values())]
    raw.index = pd.RangeIndex(len(raw)) if raw.empty else raw.index + 1
    raw.index.name = "source_row"
    return raw


def _in_scope(chunk: pd.DataFrame, spec: TableSpec) -> pd.DataFrame:
    """Keep machines 1-100. Rows whose machine ID isn't a number are KEPT,
    so the checks report them instead of the filter hiding them."""
    if spec.scope_column is None:
        return chunk
    source_column = next(k for k, v in spec.columns.items() if v == spec.scope_column)
    ids = pd.to_numeric(chunk[source_column], errors="coerce")
    return chunk[ids.isna() | ids.between(1, MAX_MACHINE_ID)]


# --------------------------------------------------------------------------- types

def parse_types(raw: pd.DataFrame, spec: TableSpec) -> pd.DataFrame:
    """Convert each column to its type. A value that can't be converted becomes missing.

    "int" must be a whole number ("3.5" fails). "flag" must be exactly "0" or "1".
    "timestamp" must match YYYY-MM-DD HH:MM:SS; "date" must match YYYY-MM-DD.
    """
    typed = pd.DataFrame(index=raw.index)
    for column, kind in spec.types.items():
        values = raw[column]
        if kind == "text":
            typed[column] = values
        elif kind == "float":
            typed[column] = pd.to_numeric(values, errors="coerce").astype("float64")
        elif kind == "int":
            numbers = pd.to_numeric(values, errors="coerce")
            typed[column] = numbers.where(numbers % 1 == 0).astype("Int64")
        elif kind == "flag":
            typed[column] = values.map({"0": False, "1": True}).astype("boolean")
        elif kind == "timestamp":
            typed[column] = pd.to_datetime(values, format=TIMESTAMP_FORMAT, errors="coerce")
        elif kind == "date":
            typed[column] = pd.to_datetime(values, format=DATE_FORMAT, errors="coerce")
        else:  # pragma: no cover - guarded by the ColumnType Literal
            raise ValueError(f"unknown column type {kind!r} for {column!r}")
    return typed


# --------------------------------------------------------------------------- validate

@dataclass(frozen=True)
class Context:
    """Facts from outside the table that some rules need."""

    # Reference name -> valid values, e.g. {"machine": frozenset({1, 2, ...})}.
    references: Mapping[str, frozenset] = field(default_factory=dict)
    calendar: tuple[pd.Timestamp, pd.Timestamp] | None = None  # first and last moment in dim_date


@dataclass(frozen=True)
class CheckResult:
    table_name: str
    rule_name: str
    severity: Severity
    rows_checked: int
    rows_failed: int


@dataclass
class Validated:
    """The outcome of checking one table."""

    spec: TableSpec
    raw: pd.DataFrame
    typed: pd.DataFrame
    results: list[CheckResult] = field(default_factory=list)
    error_masks: dict[str, pd.Series] = field(default_factory=dict)

    @property
    def passed(self) -> pd.Series:
        """True for rows that broke no error rule (warnings don't count)."""
        failed = pd.Series(False, index=self.raw.index)
        for mask in self.error_masks.values():
            failed |= mask
        return ~failed

    @property
    def clean(self) -> pd.DataFrame:
        """Typed rows that passed: these go on to core / ml."""
        return self.typed[self.passed]

    def quarantine_rows(self) -> pd.DataFrame:
        """One row per (source row, broken error rule), with the raw values as JSON."""
        frames = []
        for rule_name, mask in self.error_masks.items():
            if not mask.any():
                continue
            broken = self.raw[mask]
            frames.append(pd.DataFrame({
                "table_name": self.spec.name,
                "source_row": broken.index,
                "rule_name": rule_name,
                "row_data": broken.to_json(orient="records", lines=True).splitlines(),
            }))
        columns = ["table_name", "source_row", "rule_name", "row_data"]
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=columns)


def rules_for(spec: TableSpec, context: Context) -> list[Rule]:
    """All rules for a table: the automatic ones first, then the table's own."""
    rules: list[Rule] = []
    if spec.key:
        rules.append(Rule("unique_key", lambda df: _duplicate_keys(df, spec.key)))
    for column, reference in spec.references.items():
        if reference not in context.references:
            raise ValueError(f"{spec.name}: needs the valid {reference} values "
                             f"to check {column!r}")
        rules.append(_reference_rule(column, reference, context.references[reference]))
    if spec.calendar_columns:
        if context.calendar is None:
            raise ValueError(f"{spec.name}: needs the calendar range to check dates")
        rules += [_calendar_rule(column, *context.calendar) for column in spec.calendar_columns]
    return rules + list(spec.rules)


def _reference_rule(column: str, reference: str, valid: frozenset) -> Rule:
    return Rule(f"known_{reference}",
                lambda df: missing_reference_violations(df, column, valid))


def _calendar_rule(column: str, start: pd.Timestamp, end: pd.Timestamp) -> Rule:
    return Rule(f"in_calendar:{column}", lambda df: range_violations(df, column, start, end))


def validate(raw: pd.DataFrame, spec: TableSpec, context: Context = Context()) -> Validated:
    """Run every rule on one table.

    Each problem is reported by exactly one rule: an empty value by not_null,
    a value that didn't parse by valid_type, and every other rule ignores both.
    """
    typed = parse_types(raw, spec)
    outcome = Validated(spec=spec, raw=raw, typed=typed)

    def record(rule_name: str, severity: Severity, mask: pd.Series) -> None:
        mask = mask.fillna(False).astype(bool)
        outcome.results.append(CheckResult(
            spec.name, rule_name, severity, len(raw), int(mask.sum())))
        if severity == "error":
            outcome.error_masks[rule_name] = mask

    for column in spec.types:
        record(f"not_null:{column}", "error", null_violations(raw, column))
    for column, kind in spec.types.items():
        if kind != "text":
            record(f"valid_type:{column}", "error", raw[column].notna() & typed[column].isna())
    for rule in rules_for(spec, context):
        record(rule.name, rule.severity, rule.check(typed))
    return outcome


def _duplicate_keys(df: pd.DataFrame, key: tuple[str, ...]) -> pd.Series:
    """Duplicate keys among rows whose key is complete (missing parts are reported elsewhere)."""
    complete = df[list(key)].notna().all(axis=1)
    return duplicate_violations(df, list(key)) & complete

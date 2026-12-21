"""Row-level data quality checks on pandas DataFrames.

Topic 1.4 exercise, completed by Claude at your request (2026-12-20).
Guide: docs/learning/topic_1_4_validation_guide.md
Specification: tests/unit/test_checks.py

Shared rules for every function below
-------------------------------------
* Return a boolean Series with the SAME INDEX as ``df``.
  True means "this row BREAKS the rule". The pipeline will send those rows to
  quarantine, with the rule's name.
* A missing value (None / NaN / NaT) only breaks the not-null rule.
  Every other check treats a missing value as "not my problem" (False).
  Reason: each problem should be reported once, by the rule it belongs to.
* Invalid input raises ValueError with a message that names the problem:
  a column that isn't in ``df``, an empty list of columns, or bounds that make
  no sense. (This is the validation step that was missed in OEE and downtime.)
* Never change ``df``.

``check_required_columns`` is the one exception: it checks the whole table, not
rows, so it returns a list of the missing column names.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

import pandas as pd


def _require_column(df: pd.DataFrame, column: str) -> None:
    """Raise ValueError if ``column`` is not a column of ``df``."""
    if column not in df.columns:
        raise ValueError(f"column {column!r} is not in the DataFrame")


def check_required_columns(df: pd.DataFrame, required: Sequence[str]) -> list[str]:
    """Return the names in ``required`` that are not columns of ``df``.

    Keep the order of ``required``. Return an empty list when nothing is missing.
    """
    # A missing column is the answer here, not an error: the caller decides
    # what to do (the pipeline will stop loading that file).
    return [name for name in required if name not in df.columns]


def null_violations(df: pd.DataFrame, column: str) -> pd.Series:
    """Completeness: True where ``column`` has a missing value."""
    _require_column(df, column)
    return df[column].isna()


def range_violations(
    df: pd.DataFrame,
    column: str,
    minimum: float | None = None,
    maximum: float | None = None,
) -> pd.Series:
    """Validity: True where a value is below ``minimum`` or above ``maximum``.

    Both bounds are inclusive (a value equal to a bound is fine). Either bound
    may be None, meaning "no limit on that side", but not both.
    Raises ValueError if both bounds are None or ``minimum > maximum``.
    """
    _require_column(df, column)
    if minimum is None and maximum is None:
        raise ValueError(f"range check on {column!r} needs a minimum, a maximum or both")
    if minimum is not None and maximum is not None and minimum > maximum:
        raise ValueError(
            f"range check on {column!r}: minimum {minimum} is above maximum {maximum}"
        )

    values = df[column]
    broken = pd.Series(False, index=df.index)
    if minimum is not None:
        broken |= values < minimum
    if maximum is not None:
        broken |= values > maximum
    # Comparisons with NaN are already False; notna() makes that explicit and
    # also covers types where a missing value compares differently.
    return broken & values.notna()


def allowed_value_violations(
    df: pd.DataFrame, column: str, allowed: Iterable[object]
) -> pd.Series:
    """Validity: True where a value is not one of ``allowed``.

    Raises ValueError if ``allowed`` is empty.
    """
    _require_column(df, column)
    allowed = list(allowed)  # read once: a generator can't be checked and then used
    if not allowed:
        raise ValueError(f"allowed-value check on {column!r} has no allowed values")

    values = df[column]
    return values.notna() & ~values.isin(allowed)


def duplicate_violations(df: pd.DataFrame, columns: Sequence[str]) -> pd.Series:
    """Uniqueness: True for EVERY row whose key (``columns``) appears more than once.

    All copies are flagged, not just the second one: the pipeline can't know
    which copy is right, so a person has to decide.
    Raises ValueError if ``columns`` is empty.
    """
    columns = list(columns)
    if not columns:
        raise ValueError("duplicate check needs at least one key column")
    for column in columns:
        _require_column(df, column)

    return df.duplicated(subset=columns, keep=False)


def missing_reference_violations(
    df: pd.DataFrame, column: str, valid_values: Iterable[object]
) -> pd.Series:
    """Referential integrity: True where a value does not exist in ``valid_values``.

    Example: a telemetry row for machine 101 when the machines file only has 1-100.
    An empty ``valid_values`` is allowed: then every non-missing value breaks the rule.
    """
    _require_column(df, column)
    values = df[column]
    return values.notna() & ~values.isin(list(valid_values))

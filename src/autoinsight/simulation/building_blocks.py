"""Random building blocks the plant simulator is made from.

Topic 1.5 exercise, completed by Claude at your request (2026-12-21).
Guide: docs/learning/topic_1_5_simulation_guide.md
Specification: tests/unit/test_building_blocks.py

Shared rules for every function below
-------------------------------------
* The first argument is ``rng``, a ``numpy.random.Generator``. Draw ALL random
  numbers from it, never from ``np.random.<something>`` directly or from the
  ``random`` module. Reason: the whole simulation is created from ONE seed, so
  the same seed always gives the same data (requirement: reproducibility).
* Invalid input raises ValueError with a message that names the problem
  (validate first; same rule as the KPIs and checks).
* Never change the input you are given (arrays or DataFrames): return a new one.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------- input checks


def _check_probability(name: str, value: float) -> None:
    """Raise ValueError unless 0 <= value <= 1."""
    if not 0 <= value <= 1:
        raise ValueError(f"{name} must be between 0 and 1, got {value}")


def _check_not_negative(name: str, value: float) -> None:
    """Raise ValueError if value < 0."""
    if value < 0:
        raise ValueError(f"{name} must be 0 or more, got {value}")


# --------------------------------------------------------------------------- distributions


def poisson_counts(rng: np.random.Generator, mean: float, size: int) -> np.ndarray:
    """Counts of rare events per period, e.g. defects per shift or errors per day.

    Returns ``size`` whole numbers (0, 1, 2, ...) whose average is about ``mean``.
    Raises ValueError if ``mean`` < 0 or ``size`` < 0.
    """
    _check_not_negative("mean", mean)
    _check_not_negative("size", size)
    return rng.poisson(mean, size)


def good_parts(rng: np.random.Generator, total: np.ndarray, defect_rate: float) -> np.ndarray:
    """How many of ``total`` parts pass inspection, if each part is defective
    with probability ``defect_rate`` independently.

    ``total`` is an array of whole numbers (parts made per shift). The result has
    the same shape, and 0 <= good <= total in every position.
    Raises ValueError if ``defect_rate`` is outside 0-1 or any total is negative.
    """
    _check_probability("defect_rate", defect_rate)
    total = np.asarray(total)  # accepts lists too; never changes the caller's array
    if (total < 0).any():
        raise ValueError("total must not contain negative part counts")
    # Binomial: out of n parts, each defective with probability p, how many are defective?
    defective = rng.binomial(total, defect_rate)
    return total - defective


def delivery_delays(
    rng: np.random.Generator, on_time_rate: float, mean_days_late: float, size: int
) -> np.ndarray:
    """Days each of ``size`` deliveries arrives after its promised date.

    A delivery is on time (delay 0) with probability ``on_time_rate``.
    A late delivery is at least 1 day late, and late deliveries are on average
    ``mean_days_late`` days late. (Hint in the guide: 1 + a Poisson count.)
    Raises ValueError if ``on_time_rate`` is outside 0-1, ``mean_days_late`` < 1
    or ``size`` < 0.
    """
    _check_probability("on_time_rate", on_time_rate)
    if mean_days_late < 1:
        raise ValueError(f"mean_days_late must be at least 1, got {mean_days_late}")
    _check_not_negative("size", size)

    # Step 1: is each delivery late? (True with probability 1 - on_time_rate)
    is_late = rng.random(size) >= on_time_rate
    # Step 2: how late, if it is: minimum 1, average 1 + (mean_days_late - 1).
    days_if_late = 1 + rng.poisson(mean_days_late - 1, size)
    return np.where(is_late, days_if_late, 0)


def add_relative_noise(
    rng: np.random.Generator, values: np.ndarray, relative_sd: float
) -> np.ndarray:
    """Measurement noise that grows with the value: each value is multiplied by
    a normal random factor with mean 1 and standard deviation ``relative_sd``.

    Results below 0 become 0 (no negative quantities). ``relative_sd`` = 0
    returns an unchanged copy. Raises ValueError if ``relative_sd`` < 0.
    """
    _check_not_negative("relative_sd", relative_sd)
    values = np.asarray(values, dtype=float)
    factors = rng.normal(loc=1.0, scale=relative_sd, size=values.shape)
    # Multiplying creates a new array, so the input is never changed.
    return np.clip(values * factors, 0, None)


# --------------------------------------------------------------------------- dirty data


def inject_missing(
    rng: np.random.Generator, df: pd.DataFrame, column: str, rate: float
) -> pd.DataFrame:
    """Return a copy of ``df`` where a ``rate`` share of ``column`` is set to missing.

    Exactly ``round(rate * len(df))`` rows lose their value, chosen at random
    without repeats. Other columns don't change.
    Raises ValueError if ``column`` isn't in ``df`` or ``rate`` is outside 0-1.
    """
    if column not in df.columns:
        raise ValueError(f"column {column!r} is not in the DataFrame")
    _check_probability("rate", rate)

    result = df.copy()
    count = round(rate * len(df))
    positions = rng.choice(len(df), size=count, replace=False)  # no row picked twice
    result.loc[result.index[positions], column] = np.nan
    return result


def inject_duplicates(rng: np.random.Generator, df: pd.DataFrame, count: int) -> pd.DataFrame:
    """Return a copy of ``df`` with ``count`` randomly chosen rows appended again
    at the end, like a record entered twice. The same row may be picked more
    than once.

    The result has ``len(df) + count`` rows and a fresh 0, 1, 2, ... index.
    Raises ValueError if ``count`` < 0, or ``count`` > 0 and ``df`` is empty.
    """
    _check_not_negative("count", count)
    if count > 0 and df.empty:
        raise ValueError("can't duplicate rows of an empty DataFrame")

    positions = rng.integers(0, len(df), size=count) if count else np.array([], dtype=int)
    # pd.concat builds a new DataFrame; ignore_index gives the fresh 0, 1, 2, ... index.
    return pd.concat([df, df.iloc[positions]], ignore_index=True)

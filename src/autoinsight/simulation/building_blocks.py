"""Random building blocks the plant simulator is made from.

YOUR EXERCISE (Topic 1.5). Guide: docs/learning/topic_1_5_simulation_guide.md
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


def poisson_counts(rng: np.random.Generator, mean: float, size: int) -> np.ndarray:
    """Counts of rare events per period, e.g. defects per shift or errors per day.

    Returns ``size`` whole numbers (0, 1, 2, ...) whose average is about ``mean``.
    Raises ValueError if ``mean`` < 0 or ``size`` < 0.
    """
    raise NotImplementedError("Topic 1.5 exercise: write this function")


def good_parts(rng: np.random.Generator, total: np.ndarray, defect_rate: float) -> np.ndarray:
    """How many of ``total`` parts pass inspection, if each part is defective
    with probability ``defect_rate`` independently.

    ``total`` is an array of whole numbers (parts made per shift). The result has
    the same shape, and 0 <= good <= total in every position.
    Raises ValueError if ``defect_rate`` is outside 0-1 or any total is negative.
    """
    raise NotImplementedError("Topic 1.5 exercise: write this function")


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
    raise NotImplementedError("Topic 1.5 exercise: write this function")


def add_relative_noise(
    rng: np.random.Generator, values: np.ndarray, relative_sd: float
) -> np.ndarray:
    """Measurement noise that grows with the value: each value is multiplied by
    a normal random factor with mean 1 and standard deviation ``relative_sd``.

    Results below 0 become 0 (no negative quantities). ``relative_sd`` = 0
    returns an unchanged copy. Raises ValueError if ``relative_sd`` < 0.
    """
    raise NotImplementedError("Topic 1.5 exercise: write this function")


def inject_missing(
    rng: np.random.Generator, df: pd.DataFrame, column: str, rate: float
) -> pd.DataFrame:
    """Return a copy of ``df`` where a ``rate`` share of ``column`` is set to missing.

    Exactly ``round(rate * len(df))`` rows lose their value, chosen at random
    without repeats. Other columns don't change.
    Raises ValueError if ``column`` isn't in ``df`` or ``rate`` is outside 0-1.
    """
    raise NotImplementedError("Topic 1.5 exercise: write this function")


def inject_duplicates(rng: np.random.Generator, df: pd.DataFrame, count: int) -> pd.DataFrame:
    """Return a copy of ``df`` with ``count`` randomly chosen rows appended again
    at the end, like a record entered twice. The same row may be picked more
    than once.

    The result has ``len(df) + count`` rows and a fresh 0, 1, 2, ... index.
    Raises ValueError if ``count`` < 0, or ``count`` > 0 and ``df`` is empty.
    """
    raise NotImplementedError("Topic 1.5 exercise: write this function")

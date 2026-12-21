"""Acceptance tests for autoinsight.simulation.building_blocks.

These tests are the SPECIFICATION. Random output can't be checked against exact
numbers, so the tests check PROPERTIES instead:
  * reproducible: the same seed gives exactly the same result;
  * shape and type: right length, whole numbers where counts are expected;
  * bounds: never negative, good parts never above total;
  * averages: over many draws, close to the requested value (wide tolerances,
    many standard errors, so a correct solution never fails by bad luck).
At the bottom there's a section for tests YOU write.
"""

import numpy as np
import pandas as pd
import pytest

from autoinsight.simulation.building_blocks import (
    add_relative_noise,
    delivery_delays,
    good_parts,
    inject_duplicates,
    inject_missing,
    poisson_counts,
)

N = 200_000  # large samples make averages stable


def rng(seed=42):
    return np.random.default_rng(seed)


# ----------------------------- poisson_counts -----------------------------

def test_poisson_average_and_type():
    counts = poisson_counts(rng(), mean=3.0, size=N)
    assert counts.shape == (N,)
    assert np.issubdtype(counts.dtype, np.integer)
    assert counts.min() >= 0
    assert counts.mean() == pytest.approx(3.0, abs=0.05)


def test_poisson_zero_mean_and_zero_size():
    assert (poisson_counts(rng(), mean=0, size=10) == 0).all()
    assert poisson_counts(rng(), mean=2, size=0).shape == (0,)


def test_poisson_same_seed_same_result_different_seed_different():
    a = poisson_counts(rng(7), 3.0, 1_000)
    b = poisson_counts(rng(7), 3.0, 1_000)
    c = poisson_counts(rng(8), 3.0, 1_000)
    assert np.array_equal(a, b)
    assert not np.array_equal(a, c)


# ----------------------------- good_parts ---------------------------------

def test_good_parts_average_and_bounds():
    total = np.full(N // 2, 500)
    good = good_parts(rng(), total, defect_rate=0.02)
    assert good.shape == total.shape
    assert np.issubdtype(good.dtype, np.integer)
    assert ((good >= 0) & (good <= total)).all()
    assert good.mean() == pytest.approx(490, abs=0.5)  # 500 x (1 - 0.02)


def test_good_parts_edge_rates():
    total = np.array([0, 10, 250])
    assert np.array_equal(good_parts(rng(), total, 0.0), total)
    assert np.array_equal(good_parts(rng(), total, 1.0), np.zeros(3))


def test_good_parts_reproducible_and_input_unchanged():
    total = np.array([100, 200, 300])
    before = total.copy()
    assert np.array_equal(good_parts(rng(1), total, 0.1), good_parts(rng(1), total, 0.1))
    assert np.array_equal(total, before)


# ----------------------------- delivery_delays ----------------------------

def test_delivery_delays_on_time_share_and_late_average():
    delays = delivery_delays(rng(), on_time_rate=0.9, mean_days_late=3.0, size=N)
    assert np.issubdtype(delays.dtype, np.integer)
    assert (delays == 0).mean() == pytest.approx(0.9, abs=0.01)
    late = delays[delays > 0]
    assert late.min() >= 1
    assert late.mean() == pytest.approx(3.0, abs=0.05)


def test_delivery_delays_all_on_time_or_all_late():
    assert (delivery_delays(rng(), 1.0, 2.0, 1_000) == 0).all()
    assert (delivery_delays(rng(), 0.0, 2.0, 1_000) >= 1).all()


def test_delivery_delays_mean_late_of_exactly_one():
    # Late by at least 1 and on average 1 means every late delivery is exactly 1 day late.
    delays = delivery_delays(rng(), 0.5, 1.0, 1_000)
    assert set(np.unique(delays)) <= {0, 1}


# ----------------------------- add_relative_noise -------------------------

def test_noise_average_and_spread():
    values = np.full(N, 100.0)
    noisy = add_relative_noise(rng(), values, relative_sd=0.05)
    assert noisy.mean() == pytest.approx(100.0, abs=0.2)
    assert noisy.std() == pytest.approx(5.0, abs=0.2)  # 5% of 100


def test_noise_zero_sd_returns_unchanged_copy():
    values = np.array([1.0, 2.5, 40.0])
    result = add_relative_noise(rng(), values, 0.0)
    assert np.array_equal(result, values)
    assert result is not values


def test_noise_never_negative_and_input_unchanged():
    values = np.ones(10_000)
    before = values.copy()
    noisy = add_relative_noise(rng(), values, relative_sd=3.0)  # huge noise: many would be < 0
    assert noisy.min() == 0.0
    assert np.array_equal(values, before)


# ----------------------------- inject_missing -----------------------------

def sample_frame(rows=1_000):
    return pd.DataFrame({"shift_id": np.arange(rows), "good_qty": np.arange(rows) * 2.0})


def test_inject_missing_exact_count_and_other_columns_untouched():
    df = sample_frame()
    result = inject_missing(rng(), df, "good_qty", rate=0.05)
    assert result["good_qty"].isna().sum() == 50
    pd.testing.assert_series_equal(result["shift_id"], df["shift_id"])
    kept = result["good_qty"].notna()
    pd.testing.assert_series_equal(result.loc[kept, "good_qty"], df.loc[kept, "good_qty"])


def test_inject_missing_does_not_change_input():
    df = sample_frame()
    before = df.copy()
    inject_missing(rng(), df, "good_qty", 0.5)
    pd.testing.assert_frame_equal(df, before)


def test_inject_missing_rate_zero_and_one():
    df = sample_frame(20)
    assert inject_missing(rng(), df, "good_qty", 0.0)["good_qty"].notna().all()
    assert inject_missing(rng(), df, "good_qty", 1.0)["good_qty"].isna().all()


def test_inject_missing_reproducible():
    df = sample_frame()
    pd.testing.assert_frame_equal(inject_missing(rng(3), df, "good_qty", 0.1),
                                  inject_missing(rng(3), df, "good_qty", 0.1))


# ----------------------------- inject_duplicates --------------------------

def test_inject_duplicates_appends_copies_of_existing_rows():
    df = sample_frame(100)
    result = inject_duplicates(rng(), df, count=5)
    assert len(result) == 105
    assert list(result.index) == list(range(105))
    pd.testing.assert_frame_equal(result.iloc[:100], df)
    added = result.iloc[100:]
    assert added["shift_id"].isin(df["shift_id"]).all()
    # Each appended row is a full copy of its original.
    originals = df.set_index("shift_id").loc[added["shift_id"]]
    assert np.array_equal(originals["good_qty"].to_numpy(), added["good_qty"].to_numpy())


def test_inject_duplicates_zero_and_input_unchanged():
    df = sample_frame(10)
    before = df.copy()
    pd.testing.assert_frame_equal(inject_duplicates(rng(), df, 0), df)
    inject_duplicates(rng(), df, 3)
    pd.testing.assert_frame_equal(df, before)


def test_inject_duplicates_more_than_rows_is_allowed():
    assert len(inject_duplicates(rng(), sample_frame(2), 10)) == 12


# ----------------------------- invalid input ------------------------------

@pytest.mark.parametrize(
    "call",
    [
        lambda: poisson_counts(rng(), -1.0, 10),
        lambda: poisson_counts(rng(), 1.0, -1),
        lambda: good_parts(rng(), np.array([10]), 1.5),
        lambda: good_parts(rng(), np.array([10]), -0.1),
        lambda: good_parts(rng(), np.array([10, -1]), 0.1),
        lambda: delivery_delays(rng(), 1.2, 2.0, 10),
        lambda: delivery_delays(rng(), 0.9, 0.5, 10),
        lambda: delivery_delays(rng(), 0.9, 2.0, -1),
        lambda: add_relative_noise(rng(), np.ones(3), -0.1),
        lambda: inject_missing(rng(), sample_frame(10), "good_qty", 1.1),
        lambda: inject_duplicates(rng(), sample_frame(10), -1),
        lambda: inject_duplicates(rng(), sample_frame(0), 1),
    ],
    ids=["poisson-mean", "poisson-size", "good-rate-high", "good-rate-low", "good-negative",
         "delay-rate", "delay-mean", "delay-size", "noise-sd", "missing-rate",
         "dup-negative", "dup-empty"],
)
def test_invalid_input_raises(call):
    with pytest.raises(ValueError):
        call()


def test_inject_missing_unknown_column_names_it():
    with pytest.raises(ValueError, match="scrap_qty"):
        inject_missing(rng(), sample_frame(10), "scrap_qty", 0.1)


# ===========================================================================
# YOUR TESTS
# Ideas: good_parts with a 2-D total (a table of lines x shifts); the variance
# of poisson_counts (for a Poisson count, variance = mean); delivery_delays with
# size 0; inject_missing on a text column.
# ===========================================================================
# (Written by Claude at your request, 2026-12-21.)


def test_good_parts_works_on_a_table_of_lines_by_shifts():
    total = np.array([[500, 480, 0], [510, 495, 505]])  # 2 lines x 3 shifts
    good = good_parts(rng(), total, 0.05)
    assert good.shape == (2, 3)
    assert ((good >= 0) & (good <= total)).all()
    assert good[0, 2] == 0  # no parts made -> no good parts


def test_poisson_variance_equals_mean():
    # A defining property of the Poisson distribution: variance = mean.
    counts = poisson_counts(rng(), mean=4.0, size=N)
    assert counts.var() == pytest.approx(4.0, abs=0.1)


def test_delivery_delays_size_zero():
    assert delivery_delays(rng(), 0.9, 2.0, 0).shape == (0,)


def test_inject_missing_on_text_column():
    df = pd.DataFrame({"supplier": ["Acme", "Borg", "Cyan", "Dyna"]})
    result = inject_missing(rng(), df, "supplier", 0.5)
    assert result["supplier"].isna().sum() == 2


def test_one_generator_through_several_calls_is_reproducible():
    # How the simulator uses rng: ONE generator, passed to function after function.
    def run(seed):
        g = np.random.default_rng(seed)
        stops = poisson_counts(g, 2.0, 10)
        good = good_parts(g, np.full(10, 400), 0.03)
        delays = delivery_delays(g, 0.9, 2.5, 10)
        return stops, good, delays

    first, second = run(2015), run(2015)
    for a, b in zip(first, second, strict=True):
        assert np.array_equal(a, b)


def test_each_call_moves_the_generator_on():
    # Two calls on the SAME generator give different numbers: it doesn't restart.
    g = rng()
    assert not np.array_equal(poisson_counts(g, 3.0, 50), poisson_counts(g, 3.0, 50))

"""Acceptance tests for autoinsight.validation.checks.

These tests are the SPECIFICATION. The sample rows look like Azure PdM telemetry.
At the bottom there's a section for tests YOU write.

How to read an expected result: ``[False, True, False, ...]`` lines up with the
rows of SAMPLE, top to bottom. True = that row breaks the rule.
"""

import math

import pandas as pd
import pytest

from autoinsight.validation.checks import (
    allowed_value_violations,
    check_required_columns,
    duplicate_violations,
    missing_reference_violations,
    null_violations,
    range_violations,
)

# ---------------------------------------------------------------------------
# Six telemetry rows with planted problems. The index starts at 100 on purpose:
# results must keep the DataFrame's own index, not 0, 1, 2 ...
#
#  row  machine  hour   voltage  model     problem
#  100     1     06:00   170.0   model3    -
#  101     1     07:00     NaN   model3    voltage missing
#  102     2     06:00   -12.0   model9    negative voltage, unknown model
#  103     2     06:00   175.5   model1    same (machine, hour) as row 102
#  104    101    06:00   300.0   None      machine 101 doesn't exist; model missing
#  105     3     06:00   255.0   model4    -
# ---------------------------------------------------------------------------
SAMPLE = pd.DataFrame(
    {
        "machine_id": [1, 1, 2, 2, 101, 3],
        "datetime": pd.to_datetime(
            [
                "2015-01-01 06:00", "2015-01-01 07:00", "2015-01-01 06:00",
                "2015-01-01 06:00", "2015-01-01 06:00", "2015-01-01 06:00",
            ]
        ),
        "volt": [170.0, math.nan, -12.0, 175.5, 300.0, 255.0],
        "model": ["model3", "model3", "model9", "model1", None, "model4"],
    },
    index=[100, 101, 102, 103, 104, 105],
)
KNOWN_MACHINES = {1, 2, 3}
KNOWN_MODELS = {"model1", "model2", "model3", "model4"}


def assert_flags(result, expected):
    """Check a result is a bool Series on SAMPLE's index with the expected flags."""
    assert isinstance(result, pd.Series)
    assert list(result.index) == list(SAMPLE.index)
    assert result.dtype == bool
    assert result.tolist() == expected


# ----------------------------- Schema -------------------------------------

def test_required_columns_all_present():
    assert check_required_columns(SAMPLE, ["machine_id", "volt"]) == []


def test_required_columns_reports_missing_in_order():
    missing = check_required_columns(SAMPLE, ["rotate", "volt", "pressure"])
    assert missing == ["rotate", "pressure"]


# ----------------------------- Completeness -------------------------------

def test_null_violations_numeric():
    assert_flags(null_violations(SAMPLE, "volt"),
                 [False, True, False, False, False, False])


def test_null_violations_text():
    assert_flags(null_violations(SAMPLE, "model"),
                 [False, False, False, False, True, False])


# ----------------------------- Validity: range ----------------------------

def test_range_both_bounds():
    # Allowed 0-260: row 102 (-12) is too low, row 104 (300) too high.
    # Row 101 is missing: that's the null rule's job, so False here.
    assert_flags(range_violations(SAMPLE, "volt", minimum=0, maximum=260),
                 [False, False, True, False, True, False])


def test_range_bounds_are_inclusive():
    # 170.0 and 255.0 sit exactly on the bounds and are fine.
    assert_flags(range_violations(SAMPLE, "volt", minimum=170.0, maximum=255.0),
                 [False, False, True, False, True, False])


def test_range_minimum_only():
    assert_flags(range_violations(SAMPLE, "volt", minimum=0),
                 [False, False, True, False, False, False])


def test_range_maximum_only():
    assert_flags(range_violations(SAMPLE, "volt", maximum=260),
                 [False, False, False, False, True, False])


# ----------------------------- Validity: allowed values -------------------

def test_allowed_values():
    # model9 isn't allowed; the missing model (row 104) is the null rule's job.
    assert_flags(allowed_value_violations(SAMPLE, "model", KNOWN_MODELS),
                 [False, False, True, False, False, False])


# ----------------------------- Uniqueness ---------------------------------

def test_duplicates_flag_every_copy():
    # Rows 102 and 103 share (machine 2, 06:00). Both are flagged.
    assert_flags(duplicate_violations(SAMPLE, ["machine_id", "datetime"]),
                 [False, False, True, True, False, False])


def test_duplicates_single_column():
    # machine_id 1 appears twice, machine_id 2 twice.
    assert_flags(duplicate_violations(SAMPLE, ["machine_id"]),
                 [True, True, True, True, False, False])


def test_no_duplicates():
    # Adding volt makes every key different (rows 102 and 103 differ in volt).
    assert_flags(duplicate_violations(SAMPLE, ["machine_id", "datetime", "volt"]),
                 [False, False, False, False, False, False])


# ----------------------------- Referential integrity ----------------------

def test_missing_reference():
    assert_flags(missing_reference_violations(SAMPLE, "machine_id", KNOWN_MACHINES),
                 [False, False, False, False, True, False])


def test_missing_reference_empty_set_flags_everything_present():
    # Model is missing in row 104, so it's not flagged here.
    assert_flags(missing_reference_violations(SAMPLE, "model", set()),
                 [True, True, True, True, False, True])


# ----------------------------- Invalid input ------------------------------

@pytest.mark.parametrize(
    "call",
    [
        lambda: null_violations(SAMPLE, "rotate"),
        lambda: range_violations(SAMPLE, "rotate", minimum=0),
        lambda: allowed_value_violations(SAMPLE, "rotate", {"a"}),
        lambda: duplicate_violations(SAMPLE, ["machine_id", "rotate"]),
        lambda: missing_reference_violations(SAMPLE, "rotate", {1}),
    ],
    ids=["null", "range", "allowed", "duplicate", "reference"],
)
def test_unknown_column_raises_and_names_it(call):
    with pytest.raises(ValueError, match="rotate"):
        call()


def test_range_without_bounds_raises():
    with pytest.raises(ValueError):
        range_violations(SAMPLE, "volt")


def test_range_minimum_above_maximum_raises():
    with pytest.raises(ValueError):
        range_violations(SAMPLE, "volt", minimum=260, maximum=0)


def test_allowed_values_empty_raises():
    with pytest.raises(ValueError):
        allowed_value_violations(SAMPLE, "model", [])


def test_duplicates_no_columns_raises():
    with pytest.raises(ValueError):
        duplicate_violations(SAMPLE, [])


# ----------------------------- Doesn't change the input -------------------

def test_input_is_not_modified():
    before = SAMPLE.copy()
    null_violations(SAMPLE, "volt")
    range_violations(SAMPLE, "volt", minimum=0, maximum=260)
    allowed_value_violations(SAMPLE, "model", KNOWN_MODELS)
    duplicate_violations(SAMPLE, ["machine_id", "datetime"])
    missing_reference_violations(SAMPLE, "machine_id", KNOWN_MACHINES)
    pd.testing.assert_frame_equal(SAMPLE, before)


# ===========================================================================
# YOUR TESTS
# Ideas: an empty DataFrame (0 rows) should give an empty Series, not an error;
# allowed values with numbers instead of text; a timestamp range check.
# ===========================================================================
# (Written by Claude at your request, 2026-12-20.)

EMPTY = SAMPLE.iloc[0:0]  # same columns, 0 rows


@pytest.mark.parametrize(
    "check",
    [
        lambda df: null_violations(df, "volt"),
        lambda df: range_violations(df, "volt", minimum=0),
        lambda df: allowed_value_violations(df, "model", KNOWN_MODELS),
        lambda df: duplicate_violations(df, ["machine_id", "datetime"]),
        lambda df: missing_reference_violations(df, "machine_id", KNOWN_MACHINES),
    ],
    ids=["null", "range", "allowed", "duplicate", "reference"],
)
def test_empty_dataframe_gives_empty_mask(check):
    # A file with a header and no rows is not an error: nothing is broken.
    result = check(EMPTY)
    assert result.empty
    assert result.dtype == bool


def test_allowed_values_with_numbers():
    assert_flags(allowed_value_violations(SAMPLE, "machine_id", [1, 2, 3]),
                 [False, False, False, False, True, False])


def test_allowed_values_accepts_a_generator():
    # A generator can be read only once; the check must still see every value.
    allowed = (f"model{n}" for n in range(1, 5))
    assert_flags(allowed_value_violations(SAMPLE, "model", allowed),
                 [False, False, True, False, False, False])


def test_range_on_timestamps():
    # The core tables only cover 2014-2016 (dim_date); later readings must be caught.
    late = SAMPLE.assign(datetime=SAMPLE["datetime"].where(SAMPLE.index != 105,
                                                           pd.Timestamp("2017-03-01")))
    result = range_violations(late, "datetime",
                              minimum=pd.Timestamp("2014-01-01"),
                              maximum=pd.Timestamp("2016-12-31 23:00"))
    assert result.tolist() == [False, False, False, False, False, True]


def test_unknown_column_in_required_columns_is_not_an_error():
    # check_required_columns reports missing columns; it never raises for them.
    assert check_required_columns(SAMPLE, ["rotate"]) == ["rotate"]

"""Unit tests for the ingestion pipeline's database-free parts (Topic 1.4)."""

import json

import pandas as pd
import pytest

from autoinsight.ingestion.pipeline import (
    PipelineError,
    RunSummary,
    TableSummary,
    format_report,
    maintenance_rows,
)
from autoinsight.ingestion.sources import AI4I, AZURE_MACHINES, AZURE_TELEMETRY
from autoinsight.ingestion.validate import (
    CheckResult,
    Context,
    SourceFormatError,
    parse_types,
    read_source,
    validate,
)

CALENDAR = (pd.Timestamp("2014-01-01"), pd.Timestamp("2016-12-31 23:59:59"))
TELEMETRY_HEADER = '"datetime","machineID","volt","rotate","pressure","vibration"\n'


def write(tmp_path, name, content, encoding="utf-8"):
    path = tmp_path / name
    path.write_text(content, encoding=encoding)
    return path


def failed(validated, rule):
    return next(r.rows_failed for r in validated.results if r.rule_name == rule)


# ----------------------------- read_source --------------------------------

def test_read_source_renames_keeps_text_and_numbers_rows(tmp_path):
    path = write(tmp_path, "telemetry.csv", TELEMETRY_HEADER
                 + "2015-01-01 06:00:00,1,151.9,530.8,101.7,49.6\n"
                 + "2015-01-01 07:00:00,1,174.5,535.5,113.2,41.5\n")
    raw = read_source(path, AZURE_TELEMETRY)
    assert list(raw.columns) == ["datetime", "machine_id", "volt", "rotate", "pressure",
                                 "vibration"]
    assert list(raw.index) == [1, 2]
    assert raw.loc[1, "volt"] == "151.9"  # still text: raw is "as received"


def test_read_source_keeps_machines_1_to_100_and_unparseable_ids(tmp_path):
    path = write(tmp_path, "machines.csv", '"machineID","model","age"\n'
                 '1,"model2",18\n101,"model1",3\nabc,"model3",5\n100,"model4",7\n')
    raw = read_source(path, AZURE_MACHINES)
    # 101 is out of scope; "abc" stays so the checks can report it.
    assert raw["machine_id"].tolist() == ["1", "abc", "100"]
    assert list(raw.index) == [1, 3, 4]  # line numbers in the original file


def test_read_source_in_chunks_gives_same_result(tmp_path):
    rows = "".join(f"2015-01-01 0{h}:00:00,{m},1,2,3,4\n" for h in range(6) for m in (1, 150, 2))
    path = write(tmp_path, "telemetry.csv", TELEMETRY_HEADER + rows)
    whole = read_source(path, AZURE_TELEMETRY)
    chunked = read_source(path, AZURE_TELEMETRY, chunksize=4)
    pd.testing.assert_frame_equal(whole, chunked)
    assert len(whole) == 12


def test_read_source_handles_byte_order_mark(tmp_path):
    header = ",".join(AI4I.columns) + "\n"
    path = write(tmp_path, "ai4i.csv", header + "1,M14860,M,298.1,308.6,1551,42.8,0,0,0,0,0,0,0\n",
                 encoding="utf-8-sig")
    raw = read_source(path, AI4I)
    assert raw.loc[1, "udi"] == "1"


def test_read_source_missing_column_raises(tmp_path):
    path = write(tmp_path, "machines.csv", '"machineID","model"\n1,"model2"\n')
    with pytest.raises(SourceFormatError, match="age"):
        read_source(path, AZURE_MACHINES)


# ----------------------------- parse_types --------------------------------

def test_parse_types_turns_bad_values_into_missing():
    raw = pd.DataFrame({"machine_id": ["1", "3.5", "x"], "model": ["model1"] * 3,
                        "age": ["18", "7", ""]}, index=[1, 2, 3])
    typed = parse_types(raw, AZURE_MACHINES)
    assert typed["machine_id"].tolist()[0] == 1
    assert typed["machine_id"].isna().tolist() == [False, True, True]  # 3.5 isn't whole


# ----------------------------- validate -----------------------------------

def machines(rows):
    raw = pd.DataFrame(rows, columns=["machine_id", "model", "age"])
    raw.index = range(1, len(raw) + 1)
    return raw


def test_each_problem_is_reported_by_one_rule():
    raw = machines([["1", "model1", None],    # age empty -> not_null only
                    ["2", "model1", "old"],   # age not a number -> valid_type only
                    ["3", "model9", "70"],    # bad model and age out of range
                    ["4", "model2", "10"]])   # clean
    v = validate(raw, AZURE_MACHINES)
    assert failed(v, "not_null:age") == 1
    assert failed(v, "valid_type:age") == 1
    assert failed(v, "range:age") == 1         # only row 3; rows 1-2 aren't counted again
    assert failed(v, "allowed:model") == 1
    assert v.passed.tolist() == [False, False, False, True]
    assert v.clean["machine_id"].tolist() == [4]


def test_quarantine_has_one_row_per_broken_rule_with_raw_values():
    v = validate(machines([["3", "model9", "70"], ["4", "model2", "10"]]), AZURE_MACHINES)
    q = v.quarantine_rows()
    assert sorted(q["rule_name"]) == ["allowed:model", "range:age"]
    assert set(q["source_row"]) == {1}
    assert json.loads(q["row_data"].iloc[0]) == {"machine_id": "3", "model": "model9",
                                                 "age": "70"}


def test_duplicate_key_flags_both_copies():
    v = validate(machines([["1", "model1", "5"], ["1", "model2", "6"], ["2", "model1", "5"]]),
                 AZURE_MACHINES)
    assert v.passed.tolist() == [False, False, True]


def telemetry(rows):
    raw = pd.DataFrame(rows, columns=list(AZURE_TELEMETRY.columns.values()))
    raw.index = range(1, len(raw) + 1)
    return raw


def test_telemetry_checks_machine_and_calendar():
    raw = telemetry([["2015-01-01 06:00:00", "1", "150", "500", "100", "40"],
                     ["2015-01-01 06:00:00", "7", "150", "500", "100", "40"],   # unknown machine
                     ["2017-01-01 06:00:00", "1", "150", "500", "100", "40"],   # after dim_date
                     ["2015-01-01 07:00:00", "1", "-1", "500", "100", "40"]])   # negative volt
    context = Context(references={"machine": frozenset({1})}, calendar=CALENDAR)
    v = validate(raw, AZURE_TELEMETRY, context)
    assert failed(v, "known_machine") == 1
    assert failed(v, "in_calendar:datetime") == 1
    assert failed(v, "range:volt") == 1
    assert v.passed.tolist() == [True, False, False, False]


def test_telemetry_without_context_raises():
    with pytest.raises(ValueError, match="machine"):
        validate(telemetry([]), AZURE_TELEMETRY)


def test_ai4i_warning_reports_but_does_not_quarantine():
    raw = pd.DataFrame([
        ["1", "M1", "M", "298.1", "308.6", "1551", "42.8", "0", "1", "0", "0", "0", "0", "0"],
        ["2", "L2", "L", "298.2", "308.7", "1408", "46.3", "3", "0", "1", "0", "0", "0", "0"],
    ], columns=list(AI4I.columns.values()), index=[1, 2])
    v = validate(raw, AI4I)
    # Row 1: failure without a mode; row 2: a mode without a failure.
    assert failed(v, "failure_matches_modes") == 2
    assert v.passed.tolist() == [True, True]
    assert v.quarantine_rows().empty


# ----------------------------- shaping rows -------------------------------

def test_maintenance_rows_use_surrogate_keys():
    clean = pd.DataFrame({"datetime": pd.to_datetime(["2015-01-01 06:00"]),
                          "machine_id": pd.array([7], dtype="Int64"), "comp": ["comp2"]})
    rows = maintenance_rows(clean, {7: 70}, {"comp2": 2})
    assert rows.iloc[0].to_dict() == {"machine_key": 70,
                                      "maintenance_ts": pd.Timestamp("2015-01-01 06:00"),
                                      "component_key": 2, "data_source": "public_synthetic"}


def test_missing_surrogate_key_is_a_pipeline_error():
    clean = pd.DataFrame({"datetime": pd.to_datetime(["2015-01-01 06:00"]),
                          "machine_id": pd.array([7], dtype="Int64"), "comp": ["comp2"]})
    with pytest.raises(PipelineError):
        maintenance_rows(clean, {}, {"comp2": 2})


# ----------------------------- report -------------------------------------

def test_report_lists_only_rules_that_found_something():
    summary = RunSummary(load_id=3, source="ai4i", tables=[TableSummary(
        "ai4i", 10_000, 10_000, 0,
        (CheckResult("ai4i", "unique_key", "error", 10_000, 0),
         CheckResult("ai4i", "failure_matches_modes", "warning", 10_000, 27)))])
    report = format_report(summary)
    assert "WARNING ai4i.failure_matches_modes: 27 of 10,000 rows" in report
    assert "unique_key" not in report

"""Integration test: the full simulation on the real Azure PdM files (no database).

Skipped when the Azure files haven't been downloaded. Checks the promise in the
design: the pipeline's own rules find EXACTLY the problems the simulator injected.
"""

import pandas as pd
import pytest

from autoinsight.ingestion.sources import SOURCES
from autoinsight.ingestion.validate import Context, read_source, validate
from autoinsight.simulation.simulator import EXTERNAL_DIR, simulate, write

pytestmark = pytest.mark.integration

CALENDAR = (pd.Timestamp("2014-01-01"), pd.Timestamp("2016-12-31 23:59:59.999999"))


@pytest.fixture(scope="module")
def simulated(tmp_path_factory):
    if not (EXTERNAL_DIR / "azure_pdm" / "failures.csv").exists():
        pytest.skip("Azure PdM files not downloaded (scripts/download_datasets.py)")
    result = simulate()
    out = tmp_path_factory.mktemp("data") / "simulated"
    write(result, out)
    return result, out.parent


def test_same_seed_gives_identical_tables(simulated):
    result, _ = simulated
    again = simulate()
    for name, df in result.tables.items():
        pd.testing.assert_frame_equal(df, again.tables[name], obj=name)


def test_rules_quarantine_exactly_the_injected_rows(simulated):
    result, data_dir = simulated
    refs = {"machine": frozenset(range(1, 101)),
            "shift": frozenset({"early", "late", "night"})}
    by_file = {spec.file.split("/")[-1]: spec for spec in SOURCES["simulator"]}

    for spec in SOURCES["simulator"]:
        checked = validate(read_source(data_dir / spec.file, spec), spec,
                           Context(refs, CALENDAR))
        # Same order and hand-over of references as pipeline._load_simulator.
        for reference, table in (("line", "sim_lines"), ("supplier", "sim_suppliers"),
                                 ("material", "sim_materials")):
            if spec.name == table:
                refs[reference] = frozenset(checked.clean[f"{reference}_code"])

        file_name = spec.file.split("/")[-1]
        expected = result.manifest["files"][file_name]["expected_quarantined_rows"]
        quarantined = sorted(int(i) for i in checked.passed.index[~checked.passed])
        assert quarantined == expected, file_name
    assert set(by_file) == set(result.manifest["files"])


def test_injected_counts_match_the_plan(simulated):
    result, _ = simulated
    production = result.manifest["files"]["production.csv"]
    assert len(production["injected"]["total_count_x10_rows"]) == 5
    assert len(production["injected"]["missing_good_count_rows"]) == 22
    assert len(production["injected"]["duplicate_rows_appended"]) == 8
    assert production["rows"] == 10 * 365 * 3 + 8

"""Run the whole simulation from one seed and write it as CSV files.

    simulate()  -> SimulationResult (tables + manifest of injected problems)
    write()     -> data/simulated/*.csv and manifest.json

The files are then loaded by the Topic 1.4 pipeline (source "simulator") like any
other source. The manifest lists exactly which rows were made dirty on purpose,
so the data quality report can be checked against it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from autoinsight.config import PROJECT_ROOT
from autoinsight.simulation import plant
from autoinsight.simulation.building_blocks import inject_duplicates, inject_missing
from autoinsight.simulation.production import simulate_production
from autoinsight.simulation.supply import simulate_supply

EXTERNAL_DIR = PROJECT_ROOT / "data" / "external"
SIMULATED_DIR = PROJECT_ROOT / "data" / "simulated"

# File name -> key columns (used to find injected duplicates).
FILES = {
    "lines.csv": ("line_code",),
    "machine_lines.csv": ("machine_id",),
    "suppliers.csv": ("supplier_code",),
    "materials.csv": ("material_code",),
    "production.csv": ("line_code", "production_date", "shift_code"),
    "deliveries.csv": ("po_number",),
    "inventory.csv": ("material_code", "inventory_date"),
}


@dataclass
class SimulationResult:
    tables: dict[str, pd.DataFrame]   # file name -> rows, exactly as they will be written
    manifest: dict


def load_azure_events(external_dir: Path = EXTERNAL_DIR) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Read the Azure PdM failures and maintenance files (the simulator's real backbone)."""
    def read(name: str) -> pd.DataFrame:
        df = pd.read_csv(external_dir / "azure_pdm" / name, parse_dates=["datetime"])
        return df.rename(columns={"machineID": "machine_id"})
    return read("failures.csv"), read("maint.csv")


def simulate(seed: int = plant.SEED, external_dir: Path = EXTERNAL_DIR) -> SimulationResult:
    """Create every simulated table. The same seed always gives identical tables."""
    rng = np.random.default_rng(seed)
    failures, maintenance = load_azure_events(external_dir)

    production = simulate_production(rng, failures, maintenance)
    deliveries, inventory = simulate_supply(rng, production)

    production, production_log = _make_production_dirty(rng, _as_text_dates(production))
    deliveries, delivery_log = _make_deliveries_dirty(rng, _as_text_dates(deliveries))

    tables = {
        "lines.csv": pd.DataFrame(
            [(ln.code, ln.product, ln.ideal_cycle_time_min) for ln in plant.LINES],
            columns=["line_code", "product_name", "ideal_cycle_time_min"]),
        "machine_lines.csv": pd.DataFrame(
            [(m, plant.line_for_machine(m))
             for m in range(1, len(plant.LINES) * plant.MACHINES_PER_LINE + 1)],
            columns=["machine_id", "line_code"]),
        "suppliers.csv": pd.DataFrame([(s.code, s.name) for s in plant.SUPPLIERS],
                                      columns=["supplier_code", "supplier_name"]),
        "materials.csv": pd.DataFrame(
            [(m.code, m.name, m.unit, m.unit_cost_eur, m.supplier) for m in plant.MATERIALS],
            columns=["material_code", "material_name", "unit", "unit_cost_eur",
                     "supplier_code"]),
        "production.csv": production,
        "deliveries.csv": deliveries,
        "inventory.csv": _as_text_dates(inventory),
    }
    manifest = {
        "seed": seed,
        "data_source": "project_simulated",
        "files": {name: {"rows": len(df)} for name, df in tables.items()},
    }
    manifest["files"]["production.csv"].update(production_log)
    manifest["files"]["deliveries.csv"].update(delivery_log)
    for name, keys in FILES.items():
        manifest["files"][name]["expected_quarantined_rows"] = _expected_quarantine(
            tables[name], keys, manifest["files"][name].get("injected", {}))
    return SimulationResult(tables, manifest)


def write(result: SimulationResult, out_dir: Path = SIMULATED_DIR) -> list[Path]:
    """Write every table as CSV plus manifest.json. Overwrites earlier files."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, df in result.tables.items():
        path = out_dir / name
        df.to_csv(path, index=False, lineterminator="\n")
        paths.append(path)
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(result.manifest, indent=2) + "\n", encoding="utf-8")
    return [*paths, manifest_path]


# --------------------------------------------------------------------------- dirty data

def _make_production_dirty(rng: np.random.Generator,
                           df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Outliers (total typed x10), missing good counts, then duplicated rows."""
    df = df.copy()
    outliers = np.sort(rng.choice(len(df), size=plant.PRODUCTION_OUTLIERS, replace=False))
    df.loc[outliers, "total_count"] = df.loc[outliers, "total_count"] * 10

    df = inject_missing(rng, df, "good_count", plant.PRODUCTION_MISSING_GOOD_COUNT / len(df))
    df["good_count"] = df["good_count"].astype("Int64")  # write "12", not "12.0"
    missing = np.flatnonzero(df["good_count"].isna().to_numpy())

    original_rows = len(df)
    df = inject_duplicates(rng, df, plant.PRODUCTION_DUPLICATES)
    return df, {"injected": {
        "total_count_x10_rows": _source_rows(outliers),
        "missing_good_count_rows": _source_rows(missing),
        "duplicate_rows_appended": _source_rows(np.arange(original_rows, len(df))),
    }}


def _make_deliveries_dirty(rng: np.random.Generator,
                           df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    df = inject_missing(rng, df, "quantity_delivered",
                        plant.DELIVERY_MISSING_QUANTITY / len(df))
    df["quantity_delivered"] = df["quantity_delivered"].astype("Int64")
    missing = np.flatnonzero(df["quantity_delivered"].isna().to_numpy())
    original_rows = len(df)
    df = inject_duplicates(rng, df, plant.DELIVERY_DUPLICATES)
    return df, {"injected": {
        "missing_quantity_delivered_rows": _source_rows(missing),
        "duplicate_rows_appended": _source_rows(np.arange(original_rows, len(df))),
    }}


def _expected_quarantine(df: pd.DataFrame, keys: tuple[str, ...], injected: dict) -> list[int]:
    """Rows the pipeline must quarantine: every injected row, plus EVERY copy of a
    duplicated key (the original as well as the appended copy)."""
    rows: set[int] = set()
    for name, values in injected.items():
        if name != "duplicate_rows_appended":
            rows.update(values)
    duplicated = df.duplicated(subset=list(keys), keep=False).to_numpy()
    rows.update(_source_rows(np.flatnonzero(duplicated)))
    return sorted(rows)


def _source_rows(positions: np.ndarray) -> list[int]:
    """0-based positions -> 1-based line numbers after the header (the pipeline's source_row)."""
    return [int(p) + 1 for p in positions]


def _as_text_dates(df: pd.DataFrame) -> pd.DataFrame:
    """Dates as YYYY-MM-DD text, the format the pipeline expects."""
    df = df.copy()
    for column in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[column]):
            df[column] = df[column].dt.strftime("%Y-%m-%d")
    return df

"""Run the ingestion pipeline for one source and write raw, dq, core and ml tables.

One run of one source:
    1. dq.load_run row "running"          (own transaction, so a failure is recorded)
    2. read every file of the source      (outside the database)
    3. ONE transaction:
         replace raw tables -> check rows -> save dq results and quarantine
         -> upsert dimensions -> replace this source's fact / ml rows
    4. dq.load_run row "succeeded" or "failed"

Idempotent: step 3 replaces this source's rows instead of appending, so running
twice gives the same tables. If anything in step 3 fails, it rolls back and the
previous data stays as it was.
"""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
from sqlalchemy import Connection, Engine, text

from autoinsight.config import PROJECT_ROOT
from autoinsight.ingestion.sources import (
    AI4I,
    AZURE_ERRORS,
    AZURE_FAILURES,
    AZURE_MACHINES,
    AZURE_MAINT,
    AZURE_TELEMETRY,
    DATA_SOURCE,
    SIM_DELIVERIES,
    SIM_INVENTORY,
    SIM_LINES,
    SIM_MACHINE_LINES,
    SIM_MATERIALS,
    SIM_PRODUCTION,
    SIM_SUPPLIERS,
    SIMULATED,
    SOURCES,
    TableSpec,
)
from autoinsight.ingestion.validate import CheckResult, Context, Validated, read_source, validate

logger = logging.getLogger(__name__)

DATA_DIR = PROJECT_ROOT / "data"  # spec.file paths are relative to this
TELEMETRY_CHUNK_ROWS = 1_000_000  # telemetry.csv is 8.7 million rows (810 MB) for all machines


class PipelineError(RuntimeError):
    """The pipeline found something that should be impossible (a bug, not bad data)."""


@dataclass(frozen=True)
class TableSummary:
    table_name: str
    rows_read: int
    rows_loaded: int
    rows_quarantined: int
    results: tuple[CheckResult, ...]


@dataclass
class RunSummary:
    load_id: int
    source: str
    tables: list[TableSummary] = field(default_factory=list)


# --------------------------------------------------------------------------- entry point

def run_source(engine: Engine, source: str, data_dir: Path = DATA_DIR) -> RunSummary:
    """Load one source ("azure_pdm", "ai4i" or "simulator") end to end.

    See the module docstring. The simulator needs azure_pdm loaded first: its
    machine-to-line assignments refer to core.dim_machine.
    """
    if source not in SOURCES:
        raise ValueError(f"unknown source {source!r}; expected one of {sorted(SOURCES)}")

    load_id = _start_run(engine, source)
    logger.info("Load %s started for %s", load_id, source)
    try:
        raws = {spec.name: _read(spec, data_dir) for spec in SOURCES[source]}
        with engine.begin() as conn:
            summary = LOADERS[source](conn, load_id, raws)
    except Exception as exc:
        _finish_run(engine, load_id, "failed", f"{type(exc).__name__}: {exc}")
        raise
    _finish_run(engine, load_id, "succeeded")
    return summary


def _read(spec: TableSpec, data_dir: Path) -> pd.DataFrame:
    chunksize = TELEMETRY_CHUNK_ROWS if spec is AZURE_TELEMETRY else None
    logger.info("Reading %s", spec.file)
    return read_source(data_dir / spec.file, spec, chunksize=chunksize)


# --------------------------------------------------------------------------- per source

def _load_azure(conn: Connection, load_id: int, raws: dict[str, pd.DataFrame]) -> RunSummary:
    for spec in SOURCES["azure_pdm"]:
        _replace_raw(conn, spec, load_id, raws[spec.name])

    calendar = _calendar_range(conn)
    machines = validate(raws[AZURE_MACHINES.name], AZURE_MACHINES, Context(calendar=calendar))
    valid_ids = frozenset(int(i) for i in machines.clean["machine_id"])
    context = Context(references={"machine": valid_ids}, calendar=calendar)
    facts = [validate(raws[s.name], s, context)
             for s in (AZURE_TELEMETRY, AZURE_ERRORS, AZURE_MAINT, AZURE_FAILURES)]
    checked = [machines, *facts]
    _save_dq(conn, load_id, checked)

    _upsert_machines(conn, machines.clean)
    telemetry, errors, maint, failures = (v.clean for v in facts)
    _upsert_components(conn, set(maint["comp"]) | set(failures["failure"]))
    machine_keys = _key_map(conn, "core.dim_machine", "source_machine_id", "machine_key")
    component_keys = _key_map(conn, "core.dim_component", "component_code", "component_key")

    core_frames = {
        "core.fact_machine_telemetry": telemetry_rows(telemetry, machine_keys),
        "core.fact_machine_error": error_rows(errors, machine_keys),
        "core.fact_maintenance": maintenance_rows(maint, machine_keys, component_keys),
        "core.fact_machine_failure": failure_rows(failures, machine_keys, component_keys),
    }
    for table, frame in core_frames.items():
        conn.execute(text(f"DELETE FROM {table} WHERE data_source = :ds"), {"ds": DATA_SOURCE})
        _copy_frame(conn, table, frame)
    return _summarise(load_id, "azure_pdm", checked)


def _load_ai4i(conn: Connection, load_id: int, raws: dict[str, pd.DataFrame]) -> RunSummary:
    _replace_raw(conn, AI4I, load_id, raws[AI4I.name])
    checked = validate(raws[AI4I.name], AI4I)
    _save_dq(conn, load_id, [checked])
    conn.execute(text("DELETE FROM ml.ai4i_observation WHERE data_source = :ds"),
                 {"ds": DATA_SOURCE})
    _copy_frame(conn, "ml.ai4i_observation", ai4i_rows(checked.clean))
    return _summarise(load_id, "ai4i", [checked])


def _load_simulator(conn: Connection, load_id: int, raws: dict[str, pd.DataFrame]) -> RunSummary:
    """Project-simulated plant data (Topic 1.5). Same pattern as Azure: replace raw,
    check, upsert dimensions, replace this source's facts."""
    for spec in SOURCES["simulator"]:
        _replace_raw(conn, spec, load_id, raws[spec.name])

    refs: dict[str, frozenset] = {
        "machine": frozenset(_key_map(conn, "core.dim_machine", "source_machine_id",
                                      "machine_key")),
        "shift": frozenset(r[0] for r in conn.execute(
            text("SELECT shift_code FROM core.dim_shift"))),
    }
    calendar = _calendar_range(conn)
    checked: dict[str, Validated] = {}
    # SOURCES order guarantees lines and suppliers come before the tables that refer to them.
    for spec in SOURCES["simulator"]:
        checked[spec.name] = validate(raws[spec.name], spec, Context(refs, calendar))
        if spec is SIM_LINES:
            refs["line"] = frozenset(checked[spec.name].clean["line_code"])
        elif spec is SIM_SUPPLIERS:
            refs["supplier"] = frozenset(checked[spec.name].clean["supplier_code"])
        elif spec is SIM_MATERIALS:
            refs["material"] = frozenset(checked[spec.name].clean["material_code"])
    _save_dq(conn, load_id, list(checked.values()))

    lines = checked[SIM_LINES.name].clean
    _upsert(conn, "core.dim_line", "line_code", [
        {"line_code": r.line_code, "product_name": r.product_name,
         "ideal_cycle_time_min": float(r.ideal_cycle_time_min), "data_source": SIMULATED}
        for r in lines.itertuples()])
    _upsert(conn, "core.dim_supplier", "supplier_code", [
        {"supplier_code": r.supplier_code, "supplier_name": r.supplier_name,
         "data_source": SIMULATED}
        for r in checked[SIM_SUPPLIERS.name].clean.itertuples()])
    supplier_keys = _key_map(conn, "core.dim_supplier", "supplier_code", "supplier_key")
    _upsert(conn, "core.dim_material", "material_code", [
        {"material_code": r.material_code, "material_name": r.material_name, "unit": r.unit,
         "unit_cost_eur": float(r.unit_cost_eur),
         "supplier_key": supplier_keys[r.supplier_code], "data_source": SIMULATED}
        for r in checked[SIM_MATERIALS.name].clean.itertuples()])

    keys = {
        "machine": _key_map(conn, "core.dim_machine", "source_machine_id", "machine_key"),
        "line": _key_map(conn, "core.dim_line", "line_code", "line_key"),
        "supplier": supplier_keys,
        "material": _key_map(conn, "core.dim_material", "material_code", "material_key"),
    }
    targets = {
        "core.bridge_machine_line": machine_line_rows(
            checked[SIM_MACHINE_LINES.name].clean, keys),
        "core.fact_production_shift": production_rows(checked[SIM_PRODUCTION.name].clean, keys),
        "core.fact_delivery": delivery_rows(checked[SIM_DELIVERIES.name].clean, keys),
        "core.fact_inventory_daily": inventory_rows(checked[SIM_INVENTORY.name].clean, keys),
    }
    for table, frame in targets.items():
        conn.execute(text(f"DELETE FROM {table} WHERE data_source = :ds"), {"ds": SIMULATED})
        _copy_frame(conn, table, frame)
    return _summarise(load_id, "simulator", list(checked.values()))


LOADERS = {"azure_pdm": _load_azure, "ai4i": _load_ai4i, "simulator": _load_simulator}


# --------------------------------------------------------------------------- shaping rows
# Pure functions: clean typed rows in, rows shaped like the target table out.

def _with_machine_key(frame: pd.DataFrame, machine_keys: dict[int, int]) -> pd.Series:
    keys = frame["machine_id"].map(machine_keys)
    if keys.isna().any():  # known_machine should have stopped these rows
        raise PipelineError(f"{int(keys.isna().sum())} row(s) have no machine_key")
    return keys.astype("int64")


def _with_component_key(codes: pd.Series, component_keys: dict[str, int]) -> pd.Series:
    keys = codes.map(component_keys)
    if keys.isna().any():
        raise PipelineError(f"{int(keys.isna().sum())} row(s) have no component_key")
    return keys.astype("int64")


def telemetry_rows(clean: pd.DataFrame, machine_keys: dict[int, int]) -> pd.DataFrame:
    return pd.DataFrame({
        "machine_key": _with_machine_key(clean, machine_keys),
        "reading_ts": clean["datetime"],
        "voltage": clean["volt"],
        "rotation": clean["rotate"],
        "pressure": clean["pressure"],
        "vibration": clean["vibration"],
        "data_source": DATA_SOURCE,
    })


def error_rows(clean: pd.DataFrame, machine_keys: dict[int, int]) -> pd.DataFrame:
    return pd.DataFrame({
        "machine_key": _with_machine_key(clean, machine_keys),
        "error_ts": clean["datetime"],
        "error_code": clean["error_id"],
        "data_source": DATA_SOURCE,
    })


def maintenance_rows(clean: pd.DataFrame, machine_keys: dict[int, int],
                     component_keys: dict[str, int]) -> pd.DataFrame:
    return pd.DataFrame({
        "machine_key": _with_machine_key(clean, machine_keys),
        "maintenance_ts": clean["datetime"],
        "component_key": _with_component_key(clean["comp"], component_keys),
        "data_source": DATA_SOURCE,
    })


def failure_rows(clean: pd.DataFrame, machine_keys: dict[int, int],
                 component_keys: dict[str, int]) -> pd.DataFrame:
    return pd.DataFrame({
        "machine_key": _with_machine_key(clean, machine_keys),
        "failure_ts": clean["datetime"],
        "component_key": _with_component_key(clean["failure"], component_keys),
        "data_source": DATA_SOURCE,
    })


def _lookup(codes: pd.Series, mapping: dict, what: str) -> pd.Series:
    keys = codes.map(mapping)
    if keys.isna().any():  # the known_* rules should have stopped these rows
        raise PipelineError(f"{int(keys.isna().sum())} row(s) have no {what}")
    return keys.astype("int64")


def machine_line_rows(clean: pd.DataFrame, keys: dict[str, dict]) -> pd.DataFrame:
    return pd.DataFrame({
        "machine_key": _lookup(clean["machine_id"], keys["machine"], "machine_key"),
        "line_key": _lookup(clean["line_code"], keys["line"], "line_key"),
        "data_source": SIMULATED,
    })


def production_rows(clean: pd.DataFrame, keys: dict[str, dict]) -> pd.DataFrame:
    rows = clean.drop(columns=["line_code"])
    rows.insert(0, "line_key", _lookup(clean["line_code"], keys["line"], "line_key"))
    rows["production_date"] = rows["production_date"].dt.date
    return rows.assign(data_source=SIMULATED)


def delivery_rows(clean: pd.DataFrame, keys: dict[str, dict]) -> pd.DataFrame:
    rows = clean.drop(columns=["material_code", "supplier_code"])
    rows.insert(1, "material_key",
                _lookup(clean["material_code"], keys["material"], "material_key"))
    rows.insert(2, "supplier_key",
                _lookup(clean["supplier_code"], keys["supplier"], "supplier_key"))
    for column in ("order_date", "promised_date", "delivered_date"):
        rows[column] = rows[column].dt.date
    return rows.assign(data_source=SIMULATED)


def inventory_rows(clean: pd.DataFrame, keys: dict[str, dict]) -> pd.DataFrame:
    rows = clean.drop(columns=["material_code"])
    rows.insert(0, "material_key",
                _lookup(clean["material_code"], keys["material"], "material_key"))
    rows["inventory_date"] = rows["inventory_date"].dt.date
    return rows.assign(data_source=SIMULATED)


def ai4i_rows(clean: pd.DataFrame) -> pd.DataFrame:
    rows = clean.rename(columns={"type": "quality_variant"})
    return rows.assign(data_source=DATA_SOURCE)


# --------------------------------------------------------------------------- database steps

def _start_run(engine: Engine, source: str) -> int:
    with engine.begin() as conn:
        return conn.execute(
            text("INSERT INTO dq.load_run (source) VALUES (:source) RETURNING load_id"),
            {"source": source},
        ).scalar_one()


def _finish_run(engine: Engine, load_id: int, status: str, error: str | None = None) -> None:
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE dq.load_run SET status = :status, finished_at = now(), "
                 "error_message = :error WHERE load_id = :load_id"),
            {"status": status, "error": error, "load_id": load_id},
        )


def _calendar_range(conn: Connection) -> tuple[pd.Timestamp, pd.Timestamp]:
    """First and last moment covered by core.dim_date (timestamps must link to it)."""
    first, last = conn.execute(
        text("SELECT min(calendar_date), max(calendar_date) FROM core.dim_date")).one()
    if first is None:
        raise PipelineError("core.dim_date is empty; apply the migrations first")
    end = pd.Timestamp(last) + pd.Timedelta(days=1) - pd.Timedelta(microseconds=1)
    return pd.Timestamp(first), end


def _replace_raw(conn: Connection, spec: TableSpec, load_id: int, raw: pd.DataFrame) -> None:
    """raw keeps only the latest load of each file."""
    conn.execute(text(f"DELETE FROM raw.{spec.name}"))
    frame = raw.reset_index()
    frame.insert(0, "load_id", load_id)
    _copy_frame(conn, f"raw.{spec.name}", frame)


def _save_dq(conn: Connection, load_id: int, checked: list[Validated]) -> None:
    results = [r for v in checked for r in v.results]
    conn.execute(
        text("INSERT INTO dq.check_result (load_id, table_name, rule_name, severity, "
             "rows_checked, rows_failed) VALUES (:load_id, :table_name, :rule_name, "
             ":severity, :rows_checked, :rows_failed)"),
        [{"load_id": load_id, **vars(r)} for r in results],
    )
    for v in checked:
        quarantine = v.quarantine_rows()
        if not quarantine.empty:
            quarantine.insert(0, "load_id", load_id)
            _copy_frame(conn, "dq.quarantine", quarantine)


def _upsert_machines(conn: Connection, clean: pd.DataFrame) -> None:
    """Insert new machines, update existing ones. machine_key never changes for a machine."""
    rows = [{"id": int(r.machine_id), "model": r.model, "age": int(r.age), "ds": DATA_SOURCE}
            for r in clean.itertuples()]
    if rows:
        conn.execute(text(
            "INSERT INTO core.dim_machine (source_machine_id, model, age_years, data_source) "
            "VALUES (:id, :model, :age, :ds) "
            "ON CONFLICT (source_machine_id) DO UPDATE SET model = EXCLUDED.model, "
            "age_years = EXCLUDED.age_years, data_source = EXCLUDED.data_source"), rows)


def _upsert_components(conn: Connection, codes: set[str]) -> None:
    rows = [{"code": code, "ds": DATA_SOURCE} for code in sorted(codes)]
    if rows:
        conn.execute(text(
            "INSERT INTO core.dim_component (component_code, data_source) VALUES (:code, :ds) "
            "ON CONFLICT (component_code) DO NOTHING"), rows)


def _upsert(conn: Connection, table: str, natural_key: str, rows: list[dict]) -> None:
    """Insert new rows; update existing ones (matched on ``natural_key``), so the
    surrogate key of an existing row never changes between runs."""
    if not rows:
        return
    columns = list(rows[0])
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in columns if c != natural_key)
    conn.execute(text(
        f"INSERT INTO {table} ({', '.join(columns)}) "
        f"VALUES ({', '.join(':' + c for c in columns)}) "
        f"ON CONFLICT ({natural_key}) DO UPDATE SET {updates}"), rows)


def _key_map(conn: Connection, table: str, natural: str, surrogate: str) -> dict:
    return dict(conn.execute(text(f"SELECT {natural}, {surrogate} FROM {table}")).all())


def _copy_frame(conn: Connection, table: str, frame: pd.DataFrame) -> None:
    """Bulk-insert a DataFrame with PostgreSQL COPY (much faster than INSERT for 876k rows).

    Missing values are written as empty unquoted fields, which COPY's CSV format
    reads as NULL. ``table`` and the column names come from this module, never
    from user input, so building the SQL with an f-string is safe here.
    """
    if frame.empty:
        return
    buffer = io.StringIO()
    frame.to_csv(buffer, index=False, header=False)
    columns = ", ".join(frame.columns)
    cursor = conn.connection.driver_connection.cursor()
    with cursor.copy(f"COPY {table} ({columns}) FROM STDIN WITH (FORMAT csv)") as copy:
        copy.write(buffer.getvalue())


def _summarise(load_id: int, source: str, checked: list[Validated]) -> RunSummary:
    summary = RunSummary(load_id=load_id, source=source)
    for v in checked:
        passed = int(v.passed.sum())
        summary.tables.append(TableSummary(
            table_name=v.spec.name,
            rows_read=len(v.raw),
            rows_loaded=passed,
            rows_quarantined=len(v.raw) - passed,
            results=tuple(v.results),
        ))
    return summary


# --------------------------------------------------------------------------- report

def format_report(summary: RunSummary) -> str:
    """A plain-text DQ report: rows per table, then every rule that found something."""
    lines = [f"Load {summary.load_id} ({summary.source})", ""]
    lines.append(f"{'table':<18}{'read':>10}{'loaded':>10}{'quarantined':>13}")
    for t in summary.tables:
        lines.append(f"{t.table_name:<18}{t.rows_read:>10,}{t.rows_loaded:>10,}"
                     f"{t.rows_quarantined:>13,}")
    findings = [r for t in summary.tables for r in t.results if r.rows_failed]
    lines.append("")
    if not findings:
        lines.append("All rules passed.")
    else:
        lines.append("Rules that found problems:")
        for r in findings:
            lines.append(f"  {r.severity.upper():<8}{r.table_name}.{r.rule_name}: "
                         f"{r.rows_failed:,} of {r.rows_checked:,} rows")
    return "\n".join(lines)

# Ingestion pipeline design (Topic 1.4)

**Status:** Built by Claude on 2026-12-21 and run on the local database. The checks it uses
(`autoinsight.validation.checks`) are the Topic 1.4 exercise.

**Run it:**

```powershell
.\.venv\Scripts\python.exe scripts\run_pipeline.py            # all sources (about 30 s): azure_pdm, ai4i, simulator
.\.venv\Scripts\python.exe scripts\run_pipeline.py --source ai4i
```

## 1. Flow

```
CSV file ──read_source──> raw DataFrame (text) ──parse_types──> typed DataFrame
                │                                                    │
                └──> raw.<table>                          validate (rules)
                                                         │          │
                                          rows that pass │          │ rows that break an error rule
                                                         v          v
                                              core.* / ml.*     dq.quarantine
                                                                dq.check_result (every rule, every run)
```

| Module | Job | Touches the database? |
|---|---|---|
| `ingestion/sources.py` | What each file looks like; table-specific rules | No |
| `ingestion/validate.py` | Read, parse types, run rules, build quarantine rows | No |
| `ingestion/pipeline.py` | Run tracking, raw/dq/core/ml writes, report | Yes |
| `scripts/run_pipeline.py` | Command line, error messages, exit code | via pipeline |

Database-free parts are unit tested in `tests/unit/test_ingestion.py`.

## 2. Decisions

| # | Decision | Why |
|---|---|---|
| D1 | **raw stores every column as TEXT**, exactly as in the file (column names in snake_case). | If a value can't be parsed, the original is still there to look at. Fixing a transform bug never needs a new download. |
| D2 | **raw holds the latest load only**; dq keeps every run. | raw is a working copy (876k telemetry rows per load); dq is the audit history and is small. |
| D3 | **Machines 1–100 are filtered while reading**, but rows whose machine ID isn't a number are kept. | Project scope (data/README.md). Keeping unparseable IDs means the checks report them instead of the filter silently hiding them. |
| D4 | **Each problem is reported by exactly one rule.** Empty → `not_null`; present but unparseable → `valid_type`; every other rule ignores missing values. | Counts in the report add up and point at the real cause. |
| D5 | **Severity: error vs warning.** Errors quarantine the row; warnings only count it. | AI4I has 27 rows where `machine_failure` disagrees with the mode flags. That's how the data was published, so it loads and is reported (design C7). |
| D6 | **Duplicate keys quarantine every copy.** | The pipeline can't know which copy is right. |
| D7 | **Telemetry checks only `>= 0`, no upper limits.** AI4I temperatures must be 250–400 K. | We don't know these machines' real operating limits and won't invent them (design Q4). Kelvin values outside 250–400 would mean a unit error. |
| D8 | **Timestamps must fall inside `core.dim_date`** (read from the table, not hardcoded). | The facts' date columns reference `dim_date`; checking first turns a load failure into a quarantined row. |
| D9 | **Idempotency:** one transaction per source replaces raw, then deletes this source's rows (`data_source = 'public_synthetic'`) from facts / ml and inserts the new ones. | Running twice gives identical tables. A failure rolls everything back, so the old data stays. Deleting by `data_source` leaves future simulated rows (Topic 1.5) alone. |
| D10 | **Dimensions are upserted, not replaced** (`ON CONFLICT ... DO UPDATE`). | `machine_key` stays the same across runs, so Power BI files and saved queries keep working. A machine that disappears from the source keeps its row. |
| D11 | **`dq.load_run` is written in its own transactions** (start and finish). | If the load fails and rolls back, the failed run and its error message are still recorded. |
| D12 | **Bulk insert with PostgreSQL `COPY`.** | 876k rows in seconds; row-by-row INSERT would take minutes. |
| D13 | **Database roles deferred** to Modules 4 and 6 (see the Topic 1.4 guide, section 6). | Each role needs a password in `.env`; nothing uses them yet. |
| D14 | **A third source, `simulator`** (added in Topic 1.5, migration 006), loaded after `azure_pdm` because its machine-to-line rows refer to `core.dim_machine`. Its rows are replaced by `data_source = 'project_simulated'`, so they never touch Azure or AI4I rows. References are now general (`known_line`, `known_supplier`, ...), and every date column gets its own `in_calendar:<column>` rule. File paths are relative to `data/`. | One pipeline and one set of rules for every source; see `docs/design/simulator_design.md`. |

## 3. Rules per table

Every table automatically gets `not_null:<column>` for every column, `valid_type:<column>` for
every non-text column, and `unique_key`. Azure fact tables also get `known_machine` (the
machine passed its own checks) and `in_calendar`.

| Table | Key | Own rules |
|---|---|---|
| azure_machines | machine_id | `allowed:model` (model1–4), `range:age` (0–60) |
| azure_telemetry | machine_id, datetime | `range:volt/rotate/pressure/vibration` (≥ 0) |
| azure_errors | machine_id, datetime, error_id | `allowed:error_id` (error1–5) |
| azure_maint | machine_id, datetime, comp | `allowed:comp` (comp1–4) |
| azure_failures | machine_id, datetime, failure | `allowed:failure` (comp1–4) |
| ai4i | udi | `unique:product_id`, `allowed:type` (L/M/H), temperatures 250–400 K, rpm/torque ≥ 0, tool wear 0–32,767, `failure_matches_modes` (**warning**) |

## 4. Verification (2026-12-21, real data)

| Check | Result |
|---|---|
| First run | All rows loaded, none quarantined: telemetry 876,100; errors 1,297; maintenance 3,299; failures 764; machines 100; components 4; AI4I 10,000. Matches `data/README.md`. One warning: 27 AI4I rows (`failure_matches_modes`), as documented. |
| Second run (idempotency) | Same row counts, same `machine_key` for every machine, same checksum over all telemetry rows. Only new rows: two `dq.load_run` records. |
| Planted bad data (copy of AI4I) | Bad type `X`, empty temperature and a duplicated row: 4 rows quarantined with the right rules and their raw values; 9,997 loaded. |
| Missing columns | Run recorded as `failed` with the message; `ml.ai4i_observation` unchanged. |
| Restore | Real AI4I reloaded (10,000 rows). |

Loads 5 and 6 in `dq.load_run` are these test runs; they are kept as history.

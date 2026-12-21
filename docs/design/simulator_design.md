# Plant simulator design (Topic 1.5)

**Status:** Built by Claude on 2026-12-21, loaded into the local database. Built on the
Topic 1.5 building blocks (`autoinsight.simulation.building_blocks`).
Everything here is **invented** and labelled `project_simulated` (ADR-001). Patterns in
this data exist because we put them there; analysis of it demonstrates method, not
real-world findings.

```powershell
.\.venv\Scripts\python.exe scripts\simulate_data.py                    # writes data/simulated/
.\.venv\Scripts\python.exe scripts\run_pipeline.py --source simulator  # loads it
```

All numbers below live in one file, `src/autoinsight/simulation/plant.py`. Change them
there, and record the reason here.

## 1. Shape of the run

```
Azure PdM failures + maintenance (real backbone, machines 1-100, 2015)
   │
   ├─ production.py ─> 10 lines x 1,095 shifts: downtime, parts made, good / rework / scrap
   │                          │
   │                          └─ supply.py ─> weekly orders, deliveries, daily inventory
   │
   └─ simulator.py ─> inject dirty data ─> data/simulated/*.csv + manifest.json
                                                   │
                        scripts/run_pipeline.py ───┘ (source "simulator", Topic 1.4 rules)
```

One seed (`2015`) creates one `numpy` Generator, which is passed through every step.
The same seed writes byte-identical files (tested).

## 2. The plant

| Item | Assumption |
|---|---|
| Lines | 10 lines, one product each (brake caliper, brake disc, … engine bracket). Machines 1–10 form line L01, 11–20 L02, and so on. |
| Shifts | Early 06–14, late 14–22, night 22–06, 7 days a week, all of 2015, matching the Azure telemetry. A night shift belongs to the date it starts on. |
| Planned time | 450 minutes per shift (480 minus a 30-minute break). |
| Ideal cycle time | 0.4–2.0 minutes per part, depending on the line. |

## 3. Production per line per shift

| Step | Rule | Why |
|---|---|---|
| Unplanned stops | Each Azure **failure** on one of the line's machines stops the whole line for a repair time: 120–300 minutes depending on the component, ±30 % (relative noise), at least 30 minutes. | Azure has no repair durations, so we assume them. A serial line stops when any machine stops. |
| Planned stops | Each Azure **maintenance** row without a failure behind it means 60 minutes of scheduled work. A maintenance row at the same machine, time and component as a failure is that failure's repair, not extra work. | Keeps the two event types apart: planned vs unplanned downtime. |
| Overlaps | Stops on the same line that overlap count once (intervals are merged), then are split over the shifts they touch. | Two machines down at once don't double the lost time. |
| Minor stops | Poisson, 1.5 per shift, 5 minutes each, added to unplanned downtime. | Small stops nobody logs as failures. |
| Priority | Unplanned downtime is capped at 450 minutes; planned downtime can only use what is left. | Keeps downtime ≤ planned time (a database CHECK). |
| Performance | Line's usual share of ideal speed (0.88–0.96), −3 points on nights, −2 on Monday early shift, ±3 % noise, never above 1. | Shift and weekday patterns for Module 2 and 3 analysis. |
| Parts made | floor(run time × performance ÷ ideal cycle time). | So parts × ideal time ≤ run time always holds. |
| Quality | Good (right first time) ~ Binomial(parts, 1 − defect rate); defect rate 0.6–3.0 % by line, × 1.3 on nights. 60 % of defective parts are reworked, the rest scrapped. | FPY, defect rate, PPM, scrap and rework rate all come from one shift row. |

Result on seed 2015 (clean rows): availability 93.8 %, performance 91.0 %, quality (FPY)
98.6 %, so OEE about 84 %; 71 % of downtime is unplanned.

## 4. Supply chain

| Item | Assumption |
|---|---|
| Materials | 6 materials (steel sheet, cast iron, aluminium ingot, stainless tube, bearings, fasteners), each used by certain lines at a fixed quantity per part made, including scrapped parts. |
| Suppliers | 5 fictional suppliers, one per material group. Their behaviour (not loaded into the database; the analysis has to discover it): |

| Supplier | Lead time | On-time rate | Mean days late | In-full rate | Defect PPM |
|---|---|---|---|---|---|
| S01 steel | 7 d | 0.95 | 2.0 | 0.97 | 300 |
| S02 foundry | 10 d | 0.88 | 3.0 | 0.93 | 900 |
| S03 aluminium | 14 d | 0.92 | 2.5 | 0.95 | 500 |
| S04 tubes | 12 d | 0.80 | 4.0 | 0.90 | 1,500 |
| S05 bearings, fasteners | 5 d | 0.97 | 1.5 | 0.98 | 150 |

| Item | Assumption |
|---|---|
| Ordering | Every Monday, order up to (lead time + 7 + 7 safety days) × average daily use, minus stock and open orders, rounded up to lots of 100. The "forecast" is the year's average use: a simplification. |
| Delivery | One delivery per order. Delay from `delivery_delays`; a short delivery brings 85–99 % of the order; rejected parts ~ Binomial(delivered, PPM). |
| Inventory | Opening stock 21 days of use. Closing = previous + accepted receipts − use. Production isn't limited by material in this version; stock would be recorded as 0 (it never reaches 0 on seed 2015). |

## 5. Dirty data on purpose (requirement R3)

| File | Injected | Caught by rule | Quarantined |
|---|---|---|---|
| production.csv | 22 missing `good_count` | `not_null:good_count` | 22 |
| | 5 `total_count` typed ×10 | `parts_add_up`, `output_possible` | 5 |
| | 8 duplicated rows | `unique_key` (both copies) | 16 |
| deliveries.csv | 3 missing `quantity_delivered` | `not_null:quantity_delivered` | 3 |
| | 2 duplicated rows | `unique_key` (both copies) | 4 |

`manifest.json` lists the exact row numbers. `tests/integration/test_simulated_data.py`
checks that the pipeline's rules quarantine exactly those rows and nothing else.

## 6. Database (migration 006)

| Table | Grain / note |
|---|---|
| `core.dim_shift` | 3 rows, created by the migration (a plant rule, like `dim_date`); `shift_code` is the key. |
| `core.dim_line`, `dim_supplier`, `dim_material` | Upserted, so surrogate keys stay stable between runs. |
| `core.bridge_machine_line` | Machine → line. Separate from `dim_machine` because the machines are `public_synthetic` but the assignment is ours. |
| `core.fact_production_shift` | One line, one shift. CHECKs: downtime ≤ planned, good + rework + scrap = total. |
| `core.fact_delivery` | One purchase order and its delivery. |
| `core.fact_inventory_daily` | One material, one day. |
| `raw.sim_*` | 7 landing tables, all TEXT. `dq.load_run` accepts source `simulator`. |

Supplier behaviour parameters (section 4) are deliberately **not** in the database:
OTIF and PPM must be measured from deliveries, not looked up.

## 7. Verification (2026-12-21)

| Check | Result |
|---|---|
| Load | 10 lines, 100 machine assignments, 5 suppliers, 6 materials, 10,915 production rows, 307 deliveries, 2,190 inventory rows. |
| Quarantine vs manifest | Identical row numbers: production 43, deliveries 7. |
| Second run of all sources | Same counts, line keys and production checksum. |
| KPIs from the database with the project's KPI functions | OEE L08 June 2015 = 0.796. Supplier PPM measured 301 / 903 / 522 / 1,528 / 150 vs configured 300 / 900 / 500 / 1,500 / 150. OTIF ranks suppliers as configured (S05 0.97 best; S02 0.75 and S04 0.75 worst). |
| Tests | 15 new (12 unit, 3 integration); suite 229 passed. |

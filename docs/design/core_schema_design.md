# Core Schema Design (Topic 1.3)

**Status:** Design complete (Part C written by Claude on 2026-12-20, at your request). Applied to the local database on 2026-12-20 (migrations 001–004).
**Branch:** `feature/core-schema`

This document designs the `core` tables for the machine data **before** any SQL is written. Part A is the method, Part B one table done completely, Part C all the other tables and decisions, and Part D how a design becomes SQL.

Data you're designing for: Azure PdM (machines 1–100) and AI4I 2020. Profiles and row counts: [data/README.md](../../data/README.md). Table names come from [02_technical_architecture.md, section 2.2](../02_technical_architecture.md).

---

## Part A: How to design one table, in 6 steps

Work through these in order for every table. Write a **"because"** for every decision: the review will ask for it.

### Step 1. Write the grain as one sentence
The *grain* says what exactly one row means. Everything else follows from it.
- Good: "One row per machine per hour."
- Bad: "Telemetry data." (doesn't say what one row is)

Test it: if two rows could describe the same thing, the grain is wrong or the key is missing.

### Step 2. Fact or dimension?
| | Dimension | Fact |
|---|---|---|
| Describes | A *thing*: who, what, where, when | An *event* or *measurement* |
| Rows | Few (100 machines) | Many (876,100 readings) |
| Changes | Rarely | New rows keep arriving |
| Example | `dim_machine` | `fact_machine_telemetry` |

Facts point *to* dimensions through foreign keys. Dimensions never point to facts.

### Step 3. Choose columns and types
| Data | PostgreSQL type | Why |
|---|---|---|
| Whole number, small range (age, counts per row) | `SMALLINT` / `INTEGER` | Exact, compact |
| ID numbers | `INTEGER` | Exact |
| Measurements with decimals (volt, pressure) | `DOUBLE PRECISION` | Sensor readings are approximate anyway |
| Money | `NUMERIC(12,2)` | Exact decimals; never use floating point for money |
| Short text codes (`model3`, `comp2`) | `TEXT` | PostgreSQL has no speed gain from `VARCHAR(n)` |
| Date only | `DATE` | |
| Date and time | `TIMESTAMP` or `TIMESTAMPTZ` | See question Q1 in Part C |
| Yes/no | `BOOLEAN` | |

Rename source columns to clear `snake_case` names with units where useful: `machineID` → `source_machine_id`, `volt` → `voltage`.

### Step 4. Choose the primary key
The primary key (PK) makes each row unique and can never be NULL.
- **Natural key:** a value that already identifies the row in the real data, e.g. `machineID`.
- **Surrogate key:** a number the database makes up (`GENERATED ALWAYS AS IDENTITY`), e.g. `machine_key`.

Project convention: **dimensions get a surrogate key**, and keep the natural key as a `UNIQUE` column. Reason: if a second data source also has a "machine 1", the natural keys would clash, but surrogate keys never do.

For **facts**, the PK is often a *combination* of columns that matches the grain, e.g. (machine, hour). That's called a *composite key*. If the grain is "one event" and there's no natural combination, use a surrogate key.

### Step 5. Add the rules (constraints)
Constraints make the database itself reject bad data, so a bug in the loading code can't sneak it in.
| Constraint | Use for | Example |
|---|---|---|
| `NOT NULL` | Values that must always be present | every column unless "unknown" is a real possibility |
| `UNIQUE` | Natural keys | `source_machine_id` |
| `CHECK` | Allowed values and ranges | `age_years >= 0` |
| `REFERENCES` (foreign key) | Links to a dimension | telemetry → `dim_machine` |

Decide for each foreign key: what happens if the dimension row is deleted? For this project, the default (refuse the delete) is right.

### Step 6. Add indexes for the questions people will ask
A primary key and a `UNIQUE` constraint already create an index. Add others only for common filters or joins, e.g. "all failures for machine 42" needs an index starting with the machine column. Every index makes loading slower, so justify each one with a real query.

---

## Part B: Worked example, `core.dim_machine`

This is the full method applied to one table. Use it as the pattern for Part C.

**Grain:** one row per physical machine in the plant.
**Type:** dimension (describes a thing; 100 rows; rarely changes).

| Column | Type | Constraints | Because |
|---|---|---|---|
| `machine_key` | `INTEGER` | PK, `GENERATED ALWAYS AS IDENTITY` | Surrogate key (project convention, Step 4) |
| `source_machine_id` | `INTEGER` | `NOT NULL`, `UNIQUE` | The Azure `machineID`; needed to link source rows during loading |
| `model` | `TEXT` | `NOT NULL`, `CHECK (model ~ '^model[0-9]+$')` | Every machine has a model; the check catches typos like `Model3` |
| `age_years` | `SMALLINT` | `NOT NULL`, `CHECK (age_years BETWEEN 0 AND 60)` | Source has 0–20; 60 is a generous upper limit for a machine tool |
| `data_source` | `TEXT` | `NOT NULL`, `CHECK (data_source IN ('public_synthetic', 'public_real', 'project_simulated'))` | Provenance label, required on every table (doc 01, transparency) |

**Not included yet, on purpose:** `line_key` and `install_date` from the architecture draft. They come from the simulator (Topic 1.5) and will be added by a *new* migration then. A migration is never edited after it runs.

**Indexes:** none extra. The PK and the `UNIQUE` on `source_machine_id` already cover lookups.

**Known limitation:** `age_years` is the age at the dataset's end, not at each reading. Recorded here so nobody treats it as a time-varying value.

---

## Part C: The tables

*Completed by Claude on 2026-12-20 at your request. Read each "because": that's where the learning is.*

### Decisions that apply to every table (questions Q1–Q6)

| # | Question | Decision | Because |
|---|---|---|---|
| Q1 | `TIMESTAMP` or `TIMESTAMPTZ`? | **`TIMESTAMP`** (no time zone), documented as *plant local time* | The source gives no time zone. `TIMESTAMPTZ` would make PostgreSQL convert using a zone we'd have to invent, which is inventing data. |
| Q2 | Facts store `machine_key` or `source_machine_id`? | **`machine_key`** (the surrogate key), as a foreign key to `dim_machine` | Facts must link to the dimension's primary key. If a second data source arrives, its machine 1 gets a different `machine_key`, so facts never mix them up. The loader (Topic 1.4) looks up `machine_key` from `source_machine_id`. |
| Q3 | Link facts to `dim_date`? | **Yes**, with an extra date column that PostgreSQL computes from the timestamp (`GENERATED ALWAYS AS (... ::date) STORED`) and a foreign key to `dim_date` | Power BI and SQL reports group by day, week and month through `dim_date`. Computing the date in the database means it can never disagree with the timestamp. |
| Q4 | `CHECK` on sensor values, or validation? | **Validation (Topic 1.4)**, not `CHECK`. `core` constraints only enforce *structural* truths: keys, required values, code formats. | We don't know the valid ranges of these synthetic sensors. A `CHECK` would make a whole load fail on one bad reading. The 1.4 design is to move bad rows to quarantine and report them, so `core` only receives rows that passed. |
| Q5 | AI4I failure modes: dimension or columns? | **Five `BOOLEAN` columns** (`twf`, `hdf`, `pwf`, `osf`, `rnf`) | One observation can have several modes at once, and the set is fixed at five. A dimension would need an extra "bridge" table for one-to-many, which is complexity with no benefit here. It also matches the source exactly. |
| Q6 | Any table without `data_source`? | **`dim_date`** | It's generated by SQL, not taken from any data source, so there's no provenance to record. Every other table has `data_source` with a `CHECK` on the three allowed labels. |

### C1. `core.dim_date`

**Grain:** one row per calendar day, 2014-01-01 to 2016-12-31.
**Type:** dimension (generated with `generate_series`, not loaded from a file).

| Column | Type | Constraints | Because |
|---|---|---|---|
| `calendar_date` | `DATE` | PK | **Exception to the surrogate-key convention:** a date means the same thing in every source, so it can't clash, and a readable key makes joins and queries simpler. |
| `year` | `SMALLINT` | `NOT NULL` | Grouping by year |
| `quarter` | `SMALLINT` | `NOT NULL`, `CHECK (quarter BETWEEN 1 AND 4)` | Grouping by quarter |
| `month` | `SMALLINT` | `NOT NULL`, `CHECK (month BETWEEN 1 AND 12)` | Grouping and sorting by month |
| `month_name` | `TEXT` | `NOT NULL` | Labels in reports ("January"), so every report spells them the same way |
| `iso_year` | `SMALLINT` | `NOT NULL` | The year an ISO week belongs to. **Found in testing:** 2016-01-01 is in week 53 of ISO year *2015*, so grouping by (`year`, `iso_week`) would create a false "2016 week 53". Weekly reports group by (`iso_year`, `iso_week`). |
| `iso_week` | `SMALLINT` | `NOT NULL`, `CHECK (iso_week BETWEEN 1 AND 53)` | Weekly KPIs; ISO weeks start on Monday, as in European plants |
| `day_of_week` | `SMALLINT` | `NOT NULL`, `CHECK (day_of_week BETWEEN 1 AND 7)` | ISO numbering, 1 = Monday, so sorting gives Monday to Sunday |
| `day_name` | `TEXT` | `NOT NULL` | Labels in reports |
| `is_weekend` | `BOOLEAN` | `NOT NULL` | Filtering weekday vs weekend production |
| `is_working_day` | `BOOLEAN` | `NOT NULL` | Planned production days. For now Monday–Friday; public holidays are **not** included (documented limitation, can be updated later). |

**Range:** maintenance starts 2014-06-01 and telemetry ends 2016-01-01 06:00, so 2014-01-01 to 2016-12-31 covers every event with whole years to spare.

### C2. `core.dim_component`

**Name decision:** `dim_component`, not `dim_failure_mode`, **because** `comp1`–`comp4` are *parts* of the machine. They're used by maintenance (a part was replaced) as well as by failures (a part broke), so "failure mode" would be the wrong name for half their uses. AI4I's TWF/HDF/... are a different concept (Q5).

**Grain:** one row per component type.
**Type:** dimension (4 rows).

| Column | Type | Constraints | Because |
|---|---|---|---|
| `component_key` | `INTEGER` | PK, `GENERATED ALWAYS AS IDENTITY` | Project convention for dimensions |
| `component_code` | `TEXT` | `NOT NULL`, `UNIQUE`, `CHECK (component_code ~ '^comp[0-9]+$')` | The source code (`comp2`); `UNIQUE` so a code can't appear twice; the check catches typos |
| `data_source` | `TEXT` | `NOT NULL`, allowed labels | Provenance |

**Rows:** inserted by the loader in Topic 1.4 from the data, not typed in here, **because** the data decides which components exist.

### C3. `core.fact_machine_telemetry`

**Grain:** one row per machine per hour.
**Type:** fact (876,100 rows for machines 1–100).
**Checked in the data:** 0 duplicate (machine, hour) pairs, so the grain holds.

| Column | Type | Constraints | Because |
|---|---|---|---|
| `machine_key` | `INTEGER` | `NOT NULL`, FK → `dim_machine` | Which machine (Q2) |
| `reading_ts` | `TIMESTAMP` | `NOT NULL` | The hour of the reading (Q1) |
| `reading_date` | `DATE` | generated from `reading_ts`, FK → `dim_date` | Link to the calendar (Q3) |
| `voltage` | `DOUBLE PRECISION` | `NOT NULL` | Source `volt`. Sensor reading with decimals. No range `CHECK` (Q4). |
| `rotation` | `DOUBLE PRECISION` | `NOT NULL` | Source `rotate`; unit not stated in the source, so not put in the name |
| `pressure` | `DOUBLE PRECISION` | `NOT NULL` | Source `pressure` |
| `vibration` | `DOUBLE PRECISION` | `NOT NULL` | Source `vibration` |
| `data_source` | `TEXT` | `NOT NULL`, allowed labels | Provenance |

**Primary key:** `(machine_key, reading_ts)`, **because** that's exactly the grain.
**Indexes:** none extra. The PK index starts with `machine_key`, then time, which is exactly what "the last 24 hours for machine 42" needs.

### C4. `core.fact_machine_error`

**Checked in the data:** 308 times, the same machine has more than one row in the same hour, but never the same error code twice in that hour.
**Grain:** one row per error code raised on a machine in a given hour.
**Type:** fact (1,297 rows).

| Column | Type | Constraints | Because |
|---|---|---|---|
| `machine_key` | `INTEGER` | `NOT NULL`, FK → `dim_machine` | Which machine |
| `error_ts` | `TIMESTAMP` | `NOT NULL` | When (rounded to the hour by the source) |
| `error_date` | `DATE` | generated, FK → `dim_date` | Calendar link |
| `error_code` | `TEXT` | `NOT NULL`, `CHECK (error_code ~ '^error[0-9]+$')` | Kept as a code in the fact (a "degenerate dimension"), **because** error codes have no other attributes, so a `dim_error` table would hold nothing but the code |
| `data_source` | `TEXT` | `NOT NULL`, allowed labels | Provenance |

**Primary key:** `(machine_key, error_ts, error_code)`, **because** (machine, hour) alone isn't unique, as the check above showed.

### C5. `core.fact_maintenance`

**Checked in the data:** 755 times, the same machine has more than one row in the same hour. A technician replaced several components on the same visit.
**Grain:** one row per component replaced on a machine at a given time.
**Type:** fact (3,299 rows).

| Column | Type | Constraints | Because |
|---|---|---|---|
| `machine_key` | `INTEGER` | `NOT NULL`, FK → `dim_machine` | Which machine |
| `maintenance_ts` | `TIMESTAMP` | `NOT NULL` | When |
| `maintenance_date` | `DATE` | generated, FK → `dim_date` | Calendar link |
| `component_key` | `INTEGER` | `NOT NULL`, FK → `dim_component` | Which part was replaced |
| `data_source` | `TEXT` | `NOT NULL`, allowed labels | Provenance |

**Primary key:** `(machine_key, maintenance_ts, component_key)`, **because** one visit can replace several components.
**2014 dates:** no problem. Maintenance links to `dim_machine`, `dim_component` and `dim_date` (which starts in 2014), not to telemetry, so records from before telemetry started are allowed. That's useful history: "time since last replacement" on 1 Jan 2015 needs the 2014 records.

**Not included:** `repair_duration_min` and `is_failure_repair` from the architecture draft. The source has no repair durations, and failures get their own table (C6), so both would be invented or redundant.

### C6. Failures get their own table: `core.fact_machine_failure`

**Options considered:**
1. A flag `is_failure_repair` on `fact_maintenance`.
2. A separate fact table.

**Decision: option 2**, **because:**
- For machines 1–100, **24 of the 764 failures have no matching maintenance row**. A flag can only mark rows that exist, so option 1 would either lose those 24 failures or invent maintenance rows for them.
- Failures are the **target** of the predictive maintenance model (Module 5). A dedicated table makes "which failures happened" a simple, exact query.
- The mismatch is kept visible. Validation (Topic 1.4) reports the 24 rather than hiding them.

**Checked in the data:** 46 times, two components failed on the same machine in the same hour.
**Grain:** one row per component failure on a machine at a given time.

| Column | Type | Constraints | Because |
|---|---|---|---|
| `machine_key` | `INTEGER` | `NOT NULL`, FK → `dim_machine` | Which machine |
| `failure_ts` | `TIMESTAMP` | `NOT NULL` | When |
| `failure_date` | `DATE` | generated, FK → `dim_date` | Calendar link |
| `component_key` | `INTEGER` | `NOT NULL`, FK → `dim_component` | Which part failed |
| `data_source` | `TEXT` | `NOT NULL`, allowed labels | Provenance |

**Primary key:** `(machine_key, failure_ts, component_key)`, **because** two parts can fail in the same hour.

### C7. AI4I 2020: its own table in the `ml` schema, `ml.ai4i_observation`

**Decision:** not in `core`, **because** `core` is the integrated plant (machines linked by keys and time), and AI4I has no machine ID that matches the fleet and no timestamps, so it can't join to anything there. It's a standalone dataset for training and explaining models (Module 5), which is what the `ml` schema is for.

**Grain:** one row per observation (one product processed on the milling machine).

| Column | Type | Constraints | Because |
|---|---|---|---|
| `udi` | `INTEGER` | PK | The source's unique row id. A natural key is fine here: it's a standalone table, so there's nothing to clash with. |
| `product_id` | `TEXT` | `NOT NULL`, `UNIQUE` | Checked: unique in the data |
| `quality_variant` | `TEXT` | `NOT NULL`, `CHECK (quality_variant IN ('L', 'M', 'H'))` | Source `Type`; renamed because "type" says nothing |
| `air_temperature_k` | `DOUBLE PRECISION` | `NOT NULL` | Unit (kelvin) in the name, as the source states it |
| `process_temperature_k` | `DOUBLE PRECISION` | `NOT NULL` | Same |
| `rotational_speed_rpm` | `INTEGER` | `NOT NULL` | Whole numbers in the source |
| `torque_nm` | `DOUBLE PRECISION` | `NOT NULL` | |
| `tool_wear_min` | `SMALLINT` | `NOT NULL` | Whole minutes, 0–253 in the source |
| `machine_failure` | `BOOLEAN` | `NOT NULL` | The 0/1 target is a yes/no |
| `twf`, `hdf`, `pwf`, `osf`, `rnf` | `BOOLEAN` | `NOT NULL` | Failure modes (Q5) |
| `data_source` | `TEXT` | `NOT NULL`, allowed labels | Provenance |

**No `CHECK` that a failure has a mode (or the reverse)**, **because** the source breaks that rule in 27 rows (data/README.md). The table must hold the data as published; validation reports the inconsistency.

### Review checklist
- [x] Every table has a grain sentence, and the PK matches it
- [x] Every column has a type and a "because"
- [x] Every fact's foreign keys point to a dimension
- [x] Every index is justified by a real query (none extra needed yet)
- [x] The known data problems are handled deliberately: 24 failures without maintenance (C6), multiple rows per hour (C4, C5, C6), AI4I mode mismatches (C7)
- [x] Questions Q1–Q6 answered

**Not in this topic:** the database roles (`autoinsight_etl`, `autoinsight_reader`, ...) come with the loader in Topic 1.4, when there's something for them to do. `raw` tables are designed in 1.4 too, because they mirror the files the loader reads.

---

## Part D: From design to SQL

After the design review, you write three migration files in `database/migrations/`. The syntax below uses a **library** example (books and loans), so you translate the *pattern* to our tables yourself.

### D1. Creating schemas (`001_create_schemas.sql`)
```sql
-- A schema is a folder for tables inside one database.
CREATE SCHEMA library;
COMMENT ON SCHEMA library IS 'Example: books and loans';
```
Ours: the six schemas from the architecture, `raw`, `dq`, `core`, `mart`, `ml`, `app`.

### D2. A dimension table (`002_core_dimensions.sql`)
```sql
CREATE TABLE library.dim_book (
    book_key      INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    isbn          TEXT     NOT NULL UNIQUE,
    title         TEXT     NOT NULL,
    pages         SMALLINT NOT NULL CHECK (pages > 0),
    genre         TEXT     NOT NULL CHECK (genre IN ('fiction', 'non_fiction')),
    data_source   TEXT     NOT NULL
);
COMMENT ON TABLE library.dim_book IS 'Grain: one row per book title.';
```

### D3. A fact table with a composite key and a foreign key (`003_core_facts.sql`)
```sql
CREATE TABLE library.fact_daily_loans (
    book_key     INTEGER NOT NULL REFERENCES library.dim_book (book_key),
    loan_date    DATE    NOT NULL,
    loans        INTEGER NOT NULL CHECK (loans >= 0),
    data_source  TEXT    NOT NULL,
    PRIMARY KEY (book_key, loan_date)          -- matches the grain
);
COMMENT ON TABLE library.fact_daily_loans IS 'Grain: one row per book per day.';
```

### D4. A fact table with a surrogate key, and an extra index
```sql
CREATE TABLE library.fact_late_return (
    late_return_key INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    book_key        INTEGER   NOT NULL REFERENCES library.dim_book (book_key),
    returned_at     TIMESTAMP NOT NULL,
    days_late       SMALLINT  NOT NULL CHECK (days_late > 0),
    data_source     TEXT      NOT NULL
);
-- For "all late returns of one book, newest first":
CREATE INDEX ix_late_return_book_time
    ON library.fact_late_return (book_key, returned_at);
```

### D5. Order matters
A table must exist before another table can reference it. So: schemas first, then dimensions, then facts. That's why there are three numbered files.

### D6. Running and checking
```powershell
.\.venv\Scripts\python.exe scripts\apply_migrations.py --status
.\.venv\Scripts\python.exe scripts\apply_migrations.py
```
Then look at the result in pgAdmin (database `autoinsight` → Schemas). If a migration fails, PostgreSQL's message is printed and **nothing from that file is kept**, so you can fix the file and run again. Once a file has run successfully, don't edit it: add a new numbered file instead (the runner refuses edited files).

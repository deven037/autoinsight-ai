# Core Schema Design (Topic 1.3)

**Status:** In progress. **Designer:** you. **Reviewer:** Claude.
**Branch:** `feature/core-schema`

This document is where you design the `core` tables for the machine data **before** writing any SQL. Part A teaches the method, Part B shows one table done completely, Part C is yours to fill in, and Part D shows how to turn a design into SQL.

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

## Part C: Your tables

Fill in one section per table, in the same format as Part B. Delete the hints as you go.

### C1. `core.dim_date`
*Hint: a dimension with one row per calendar day, created by SQL rather than loaded from a file. Columns from the architecture draft: date, day_of_week, week, month, quarter, year, is_working_day. Which range of dates must it cover? (Look at the date ranges in data/README.md.)*

**Grain:**
**Type:**

| Column | Type | Constraints | Because |
|---|---|---|---|
| | | | |

### C2. `core.dim_component`
*Hint: Azure has four components, comp1–comp4, used by both maintenance and failures. The architecture draft called this `dim_failure_mode`; decide which name fits better, and say why. AI4I's failure modes (TWF, HDF, ...) are a different thing: see Q5.*

**Grain:**
**Type:**

| Column | Type | Constraints | Because |
|---|---|---|---|
| | | | |

### C3. `core.fact_machine_telemetry`
*Hint: 876,100 rows. What is one row? What combination of columns makes it unique? Which question will be asked most often ("the last 24 hours for machine 42")?*

**Grain:**
**Type:**

| Column | Type | Constraints | Because |
|---|---|---|---|
| | | | |

**Indexes:**

### C4. `core.fact_machine_error`
*Hint: can the same machine have two different errors in the same hour? Check before you choose the key.*

**Grain:**
**Type:**

| Column | Type | Constraints | Because |
|---|---|---|---|
| | | | |

### C5. `core.fact_maintenance`
*Hint: maintenance starts in 2014-06, before telemetry. Does that break any rule you've set?*

**Grain:**
**Type:**

| Column | Type | Constraints | Because |
|---|---|---|---|
| | | | |

### C6. Failures: `core.fact_machine_failure`, or a flag on `fact_maintenance`?
*Hint: the architecture draft folded failures into maintenance (`is_failure_repair`). But 186 failures have no matching maintenance row. Decide: separate table, or flag plus a rule for the 186? Write both options and pick one.*

**Decision and reasoning:**

### C7. AI4I 2020
*Hint: AI4I has no machine ID linking to the fleet and no timestamps. Does it belong in `core` at all, or in its own table for the ML work (Module 5)? Which schema?*

**Decision and reasoning:**

---

### Questions to answer (write the answers here)

| # | Question | Your answer and reasoning |
|---|---|---|
| Q1 | `TIMESTAMP` or `TIMESTAMPTZ`? The source times have no time zone. | |
| Q2 | Should facts store `machine_key` (surrogate) or `source_machine_id`? | |
| Q3 | Should facts link to `dim_date` with a key column, or just keep the timestamp? | |
| Q4 | Telemetry values: should the database reject impossible readings (e.g. negative voltage) with `CHECK`, or should validation in Topic 1.4 report them? | |
| Q5 | AI4I failure modes (TWF, HDF, PWF, OSF, RNF): a dimension table, or columns? | |
| Q6 | Every table needs `data_source`. Is there any table where it isn't needed? | |

### Review checklist (I'll go through this with you)
- [ ] Every table has a grain sentence, and the PK matches it
- [ ] Every column has a type and a "because"
- [ ] Every fact's foreign keys point to a dimension
- [ ] Every index is justified by a real query
- [ ] The known data problems (data/README.md) are handled deliberately, not by accident
- [ ] Questions Q1–Q6 answered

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
